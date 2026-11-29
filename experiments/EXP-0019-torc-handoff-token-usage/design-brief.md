# Gryphon slicer work order

Prepare the Hi3D gryphon from RUN-0017-019 for offline slicing. Deliver a mesh another operator can reproduce and evidence of what the slicer did.

1. Verify `input/gryphon.glb` against SHA-256 `e477200a046e70a418b6af87b533104c09f9013b613252f4e4ea41a3604c7dfe`. Work from a copy. Record the original triangle count.
2. Use Blender's Collapse decimation to target 100,000 triangles across the figure. Preserve the figure's proportions and scale the longest axis to 55.3 mm. Export an STL in millimetres. Save the executable recipe, actual triangle count, bounding-box dimensions and output hash. The tolerances are 5,000 triangles and 0.1 mm on the longest axis.
3. Slice the STL locally with the supplied OrcaSlicer configuration. Save the effective profile, command, exit status, warnings, repair messages and output hash. Check the toolpath for model extrusion on at least two layers. Distinguish an observed repair from an unreported repair count.
4. Put the files, logs, and a short account of the result under `output/`. If an operation fails, retain that attempt and its evidence. Record any retry or intervention. The deliverable ends at slicer export.
