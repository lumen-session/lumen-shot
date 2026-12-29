# lumen-shot

lumen-shot: screenshots and screen recordings. A selection can be drawn on before it is kept or copied: pencil, arrow,
text, eraser, mosaic and blur, with undo.

Part of [Lumen](https://github.com/lumen-session/lumen-session). Split out of `madkoding/lumen-wm`, with its history.

## Build

```sh
meson setup build --prefix=$PREFIX && meson install -C build
```

## Test

At run time and in its tests it uses: [lumen-common](https://github.com/lumen-session/lumen-common). From a checkout of
[lumen-session](https://github.com/lumen-session/lumen-session), with this repository in `components/lumen-shot`:

```sh
./fetch.sh && ./build.sh $PREFIX lumen-shot && ./test.sh $PREFIX lumen-shot
```
