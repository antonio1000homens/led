import json
import unittest
from unittest.mock import patch

from backend.object_storage import (
    JsonObjectStore,
    MirroredJsonObjectStore,
    RefreshingR2Client,
    create_json_object_store,
    _cached_r2_client,
)


class Body:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.value


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.puts = []

    def get_object(self, Bucket, Key):
        if (Bucket, Key) not in self.objects:
            error = RuntimeError("not found")
            error.response = {"Error": {"Code": "NoSuchKey"}}
            raise error
        data, metadata = self.objects[(Bucket, Key)]
        return {"Body": Body(data), **metadata}

    def put_object(self, **kwargs):
        self.puts.append(kwargs)
        self.objects[(kwargs["Bucket"], kwargs["Key"])] = (
            kwargs["Body"],
            {key: kwargs[key] for key in ("ContentType", "CacheControl") if key in kwargs},
        )


class ObjectStorageTests(unittest.TestCase):
    def test_s3_json_writes_keep_metadata_and_encryption(self):
        client = FakeS3()
        store = JsonObjectStore("site", client, server_side_encryption=True)
        store.put_json("api/screens", {"screens": []}, cache_control="no-store")
        put = client.puts[0]
        self.assertEqual(json.loads(put["Body"]), {"screens": []})
        self.assertEqual(put["ServerSideEncryption"], "AES256")
        self.assertEqual(put["ContentType"], "application/json")

    def test_mirror_writes_both_and_reads_from_primary(self):
        primary, mirror = FakeS3(), FakeS3()
        store = MirroredJsonObjectStore(
            JsonObjectStore("primary", primary, server_side_encryption=False),
            JsonObjectStore("mirror", mirror, server_side_encryption=True),
            "s3",
        )
        store.put_json("state/feed-cache.json", {"feeds": {}}, cache_control="no-store")
        self.assertIn(("primary", "state/feed-cache.json"), primary.objects)
        self.assertIn(("mirror", "state/feed-cache.json"), mirror.objects)
        self.assertEqual(mirror.puts[0]["ServerSideEncryption"], "AES256")

    def test_r2_configuration_does_not_send_s3_encryption_header(self):
        s3, r2 = FakeS3(), FakeS3()
        store = create_json_object_store(
            "site",
            {"STATE_STORAGE_BACKEND": "r2", "R2_BUCKET_NAME": "private-live", "CLOUDFLARE_ACCOUNT_ID": "a" * 32},
            s3_client=s3,
            r2_client=r2,
        )
        store.put_json("api/screens", {}, cache_control="no-store")
        self.assertEqual(r2.puts[0]["Bucket"], "private-live")
        self.assertNotIn("ServerSideEncryption", r2.puts[0])

    def test_missing_object_returns_independent_default(self):
        store = JsonObjectStore("site", FakeS3(), server_side_encryption=False)
        first = store.get_json("missing", {"feeds": {}})
        first["feeds"]["x"] = True
        self.assertEqual(store.get_json("missing", {"feeds": {}}), {"feeds": {}})



class RefreshingR2ClientTests(unittest.TestCase):
    class FakeSSM:
        def __init__(self):
            self.access_key_id = "old"
            self.calls = 0

        def get_parameter(self, **_kwargs):
            self.calls += 1
            return {"Parameter": {"Value": json.dumps({
                "access_key_id": self.access_key_id,
                "secret_access_key": "test-secret",
            })}}

    def test_refresh_after_ttl_without_lambda_restart(self):
        ssm, now, used = self.FakeSSM(), [0.0], []
        class Client:
            def __init__(self, key):
                self.key = key
            def put_object(self, **_kwargs):
                used.append(self.key)
        client = RefreshingR2Client(
            "test-account", "/led/deploy/test",
            ssm_client=ssm, refresh_seconds=60, clock=lambda: now[0],
            client_factory=lambda key, secret: Client(key),
        )
        client.put_object(Bucket="test", Key="a", Body=b"{}")
        ssm.access_key_id = "rotated"
        now[0] = 61.0
        client.put_object(Bucket="test", Key="a", Body=b"{}")
        self.assertEqual(used, ["old", "rotated"])

    def test_auth_failure_immediately_reloads_and_retries_once(self):
        ssm, used = self.FakeSSM(), []
        class AuthError(Exception):
            response = {"Error": {"Code": "InvalidAccessKeyId"}}
        class Client:
            def __init__(self, key):
                self.key = key
            def put_object(self, **_kwargs):
                used.append(self.key)
                if self.key == "old":
                    raise AuthError()
        client = RefreshingR2Client(
            "test-account", "/led/deploy/test",
            ssm_client=ssm, client_factory=lambda key, secret: Client(key),
        )
        # First request loads old credentials. A rotation during a warm
        # container is detected by the next failed request.
        client._current_client()
        ssm.access_key_id = "rotated"
        client.put_object(Bucket="test", Key="a", Body=b"{}")
        self.assertEqual(used, ["old", "rotated"])


    def test_default_refresh_reduces_per_minute_decrypts(self):
        ssm, now = self.FakeSSM(), [0.0]
        client = RefreshingR2Client(
            "test-account", "/led/deploy/test",
            ssm_client=ssm, clock=lambda: now[0],
            client_factory=lambda key, secret: FakeS3(),
        )
        for minute in range(60):
            now[0] = minute * 60.0
            client.put_object(Bucket="test", Key="a", Body=b"{}")
            client.get_object(Bucket="test", Key="a")
        self.assertEqual(ssm.calls, 1)
        now[0] = 3600.0
        client.put_object(Bucket="test", Key="a", Body=b"{}")
        self.assertEqual(ssm.calls, 2)

    def test_non_auth_failure_does_not_decrypt_again(self):
        ssm = self.FakeSSM()
        class Client:
            def get_object(self, **_kwargs):
                raise RuntimeError("network error")
        client = RefreshingR2Client(
            "test-account", "/led/deploy/test", ssm_client=ssm,
            client_factory=lambda key, secret: Client(),
        )
        with self.assertRaisesRegex(RuntimeError, "network error"):
            client.get_object(Bucket="test", Key="a")
        self.assertEqual(ssm.calls, 1)


class WarmR2StoreTests(unittest.TestCase):
    def setUp(self):
        _cached_r2_client.cache_clear()
        self.addCleanup(_cached_r2_client.cache_clear)
        self.env = {
            "STATE_STORAGE_BACKEND": "r2",
            "CLOUDFLARE_ACCOUNT_ID": "a" * 32,
            "R2_CREDENTIALS_PARAMETER_NAME": "/led/deploy/test",
        }

    def test_repeated_store_creation_shares_client_and_decryption(self):
        ssm = RefreshingR2ClientTests.FakeSSM()
        with patch("backend.object_storage.RefreshingR2Client", side_effect=lambda account, name:
                   RefreshingR2Client(account, name, ssm_client=ssm,
                                      client_factory=lambda key, secret: FakeS3())):
            first = create_json_object_store("site", self.env, s3_client=FakeS3())
            first.put_json("api/screens", {"screens": []}, cache_control="no-store")
            second = create_json_object_store("site", self.env, s3_client=FakeS3())
            self.assertIs(first.client, second.client)
            self.assertEqual(second.get_json("api/screens", None), {"screens": []})
            self.assertEqual(ssm.calls, 1)
            other = create_json_object_store(
                "site", {**self.env, "R2_CREDENTIALS_PARAMETER_NAME": "/led/deploy/other"},
                s3_client=FakeS3(),
            )
            self.assertIsNot(other.client, first.client)
            self.assertEqual(ssm.calls, 1)  # lazy, no read until needed

    def test_injected_ssm_is_not_shared(self):
        first = create_json_object_store(
            "site", self.env, s3_client=FakeS3(), ssm_client=RefreshingR2ClientTests.FakeSSM(),
        )
        second = create_json_object_store(
            "site", self.env, s3_client=FakeS3(), ssm_client=RefreshingR2ClientTests.FakeSSM(),
        )
        self.assertIsNot(first.client, second.client)

    def test_s3_only_never_creates_r2_client(self):
        with patch("backend.object_storage.RefreshingR2Client") as factory:
            create_json_object_store("site", {"STATE_STORAGE_BACKEND": "s3"}, s3_client=FakeS3())
            factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
