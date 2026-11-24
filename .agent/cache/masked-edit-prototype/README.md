# Masked crop compositing prototype

This CPU-only prototype handles the final compositing step for targeted local edits. It is separate from full-image generation and accepts a source image, an already generated crop, a full-frame grayscale mask (white edits, black preserves, grey blends), and the crop box in source coordinates.

```
python3 .agent/cache/masked-edit-prototype/composite_crop.py \
  --source SOURCE.png --crop GENERATED_CROP.png --mask FULL_SIZE_MASK.png \
  --box LEFT TOP RIGHT BOTTOM --output NEW_RESULT.png
```

The tool refuses an empty or out-of-bounds mask, invalid crop coordinates, an existing output, and non-PNG output. Pixels outside the mask are preserved after converting the source to RGB; alpha, colour-profile metadata and high-bit-depth values are not preserved. A soft mask can blend the seam. The tool does not generate the crop or assess anatomy; those remain separate model and review steps. This is an uncommitted prototype, not an established pipeline interface.

The hand test exposed two integration requirements: the model must receive an opaque image separate from its mask, and the original must be composited after VAE decode if untouched pixels need to remain exact. The returned hand crops still had an unclear thumb; compositing does not fix that anatomy.
