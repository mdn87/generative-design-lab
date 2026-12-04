# EXP-0028 decision record

**Matt accepted the bridge for a limited pilot.** Use a job-local Blender process for similar edits on disposable scenes, with independent checkpoints and export verification. Matt waived further user testing for this experiment. [Recorded workflow decision](evidence/workflow-decision.json)

Matt judged the two gryphons a **tie** and rated each **4/5**. After the vote, UTP revealed A as the session-targeted Blender bridge and B as the scripted recipe. Matt supplied no written reason. [Recorded ballot](evidence/visual-ballot.json)

## Desktop measurements

Both routes produced 99,999-triangle meshes at the target 55.3 mm scale. All four submitted meshes replayed from the original GLB in fresh Blender processes and produced model extrusion on 201 layers in both slicing passes.

| Execution order | Scripted recipe | Session-targeted bridge | Time saved |
|---|---:|---:|---:|
| Recipe first | 253.8 s | 156.0 s | 97.8 s (38.5%) |
| Bridge first | 256.5 s | 153.1 s | 103.4 s (40.3%) |

Each clock ran through independent verification and sealing. In both orders the scripted tool exceeded its 150-second response window, then the worker found and checked its export. These times measure the complete workflows on this machine. The first bridge job took 189.3 seconds when the measured download, failed launcher and qualifying probe are added. The broader workstation preparation interval was 483.2 seconds and included shared setup. [Measurements and timing boundaries](evidence/execution.json)

## Inspection and recovery

With two Blender processes open, the agent measured the intended object and identified a secret code and shape visible only in the image returned by the bridge. Independent fingerprints matched before and after for both scenes. [Inspection receipt](runs/RUN-0028-002/native-receipt.json)

Both routes reported the missing modifier, preserved an earlier 1.01× edit, and restored the original geometry from a checkpoint. The exported STL survived and independently reimported with its original hash. The failed call stopped before changing the object, so automatic rollback after a partial edit remains untested. [Recipe receipt](runs/RUN-0028-007/native-receipt.json) · [Bridge receipt](runs/RUN-0028-008/native-receipt.json)

Mesh QA found open surfaces and OrcaSlicer warned about floating regions. The runs ended at digital slicing.

## Planning record before execution

The experiment is proposed. Planning established the comparison and tested the review formats. Measurements from the Blender bridge, a human ballot and an adoption decision are open. [Experiment protocol](protocol.md) · [Planning evidence](planning-evidence.json)
