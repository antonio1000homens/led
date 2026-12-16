# Board font

`font5x7.bdf` is the editable source for the public-domain 5×7 board font.
The uppercase and lowercase acute E glyphs support names such as Atlético.
After editing the source, regenerate the font staged for the MatrixPortal with:

```sh
bdftopcf -o font5x7.pcf fonts/font5x7.bdf
```

Run that command from the repository root. The board loads `/font5x7.pcf`
when the application starts.
