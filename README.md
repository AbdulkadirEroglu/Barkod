# Quick Label Printer

Simple Python script that creates a `100x100 mm` raw `ZPL` label with two centered lines. The text is first rendered as an image, then embedded into ZPL so Turkish characters print correctly on a raw Zebra-style label printer.

## Usage

Generate the raw label file:

```bash
python3 print_label.py "MUSTAFA ŞAHİN" "İSTANBUL"
```

Print it right away as raw ZPL:

```bash
python3 print_label.py "MUSTAFA ŞAHİN" "İSTANBUL" --print
```

Print 20 copies of the same label:

```bash
python3 print_label.py "MUSTAFA ŞAHİN" "İSTANBUL" --print --copies 20
```

Pick a specific printer:

```bash
python3 print_label.py "ÜRÜN KODU" "ÇİLEK REÇELİ" --printer Zebra-Label --print -c 20
```

Save a PNG preview too:

```bash
python3 print_label.py "MUSTAFA ŞAHİN" "İSTANBUL" --preview-output preview.png
```

The output defaults to `label_output.zpl`. You can change it with `--output mylabel.zpl`.