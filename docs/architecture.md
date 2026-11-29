# Architecture

## Core shape

```text
Human design problem and conventional baseline
                    |
                    v
             Experiment record
                    |
          +---------+---------+
          |                   |
          v                   v
   Manual or hosted       External runner
      workflow        FusionAI / ComfyUI / API
          |                   |
          +---------+---------+
                    v
             Immutable run evidence
                    |
        +-----------+-----------+
        |           |           |
        v           v           v
   Human review  Advisory AI  Automated/process
                   review         observation
        |           |           |
        +-----------+-----------+
                    v
          Human conclusion and verdict
                    |
         +----------+-----------+
         |                      |
         v                      v
  Technique knowledge    Capability progression
         |                      |
         +----------+-----------+
                    v
            Benchmark reruns
```

## Why the experiment is central

Tool-centered notes decay as interfaces and models change. An experiment anchors knowledge to a design problem, baseline, evidence, and conclusion. New tools can be tested against the same benchmark without rewriting the underlying question.

The experiment is also the join point between learning and production. It can show that a model generated an attractive artifact while still concluding that the workflow was not useful because cleanup, cost, control, or licensing failed the production requirement.

## Data model


### External resource

Tracks a dated candidate without treating it as tested knowledge. It records delivery model, license class, official links, risks, and experiment fit.

### Style direction

Defines a reusable visual contract sourced from one or more external systems. It separates fixed layout relationships from changeable surface treatment and links the direction to experiments.

### Experiment

Defines the question before generation begins:

- problem and intended deliverable
- conventional baseline
- hypothesis
- independent, controlled, and dependent variables
- success criteria
- linked capability and optional benchmark
- planned runs
- human conclusion and verdict

### Run

Captures one execution:

- generator, provider, model revision, seed, and parameters
- workflow name, version, and hash
- prompts as evidence references
- input and output assets
- timing, cost, hardware, and software environment
- the single meaningful variable changed from the prior run
- error and partial-result evidence

### Evaluation

Captures one review of one run. Multiple evaluations may exist for the same run. A human review, advisory AI critique, automated metric, and Aire observation are separate records rather than blended into one score.

### Technique

Stores the durable principle only after evidence exists. Model-specific recipes can be listed as implementations, but the technique title and core principle should survive a model replacement.

### Capability

Tracks whether a practical design ability has been learned, demonstrated, retained, or lost. Capability state is updated from evidence, not from course completion or time spent.

### Benchmark

Freezes enough of the design problem, inputs, rubric, and protocol to permit meaningful reruns. It is the mechanism for comparing a new model or workflow to the previous best without relying on memory.

## Storage model

External resource and style-direction records sit upstream of experiments:

```text
external resource facts + community research
                    |
                    v
            style direction or test candidate
                    |
                    v
                 experiment
                    |
                    v
             durable knowledge
```

JSON stores machine-readable state. Markdown stores briefs, reasoning, observations, and conclusions. Binary assets may be committed when small and permitted, stored with Git LFS, or referenced through immutable manifests with hashes.

The static dashboard is generated from repository records. It is a view, not a second source of truth.

## Phase boundary

The seed deliberately stops before adding a database, queue, model router, or autonomous improvement loop. Those choices should be based on the friction observed during the first 10 to 20 real experiments.
