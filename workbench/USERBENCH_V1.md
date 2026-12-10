# Network training userbench V1

Open /userbench in the existing local Workbench, or launch it from Capability
launcher. The old /learning teaching lab remains unchanged apart from a link.

1. Load XOR, OR, AND or circle examples, or label your own two-dimensional
   points on the canvas. Import old teaching data or a saved network.
2. Choose seed, hidden size and spike-code window. Train the existing bounded
   random-DAG tanh/logistic ANN. Checking examples never enter training.
3. Compare classification agreement of ANN and signed-rate spike-code model;
   view the decision fields and per-node local-window spike raster.
4. Save frozen weights, graph, examples, metrics and codec. Reload without
   retraining. No browser network upload. Save exports privately if they
   contain sensitive data. Training and evaluation are small development
   examples, not claims of generalization; repeated check tuning is leakage.

The conversion uses signed event count encoding of activations, deterministic
phase accumulators, weighted integrated counts and the ANN's static
nonlinearities. It is a layerwise rate-code approximation, NOT a conventional
end-to-end LIF dynamics simulation, native RF weight conversion, or independent
SNN training. Each node has its own window; no measured global latency.
Python independently replays the count arithmetic and check predictions
against the frozen JSON, not the training process. Floating-point threshold
ties can differ across languages; import fails on disagreement rather than
silently certifying it.

From repository root, after exporting my-network.json:

    python -m research.pretrained_network verify my-network.json
    python -m research.pretrained_network import my-network.json nsr-assets

The importer returns a SHA-named file, sharing the existing skill asset
content-addressed storage. Use that path in:

    python -m research.pretrained_network predict nsr-assets/<sha>.json 0.5 -0.5
    python -m research.pretrained_network project nsr-assets/<sha>.json

Project returns an exact observed table of the frozen spike-code model on
four discrete endpoints (-1,-1),(-1,+1),(+1,-1),(+1,+1) and an explicitly
unreviewed registry candidate. It is not automatically admitted to the
compiler or native substrate. No execution authority, arbitrary code, pickle
or external control. The next conversion stage must train/calibrate actual
RF cells and ports against frozen ANN/SNN teacher outputs, evaluate raw
measurements and matched interventions, and reject transfer when performance
does not survive. Larger vector/sequence tasks and supervised native training
are separate milestones.

## Measured RF transfer

See [RF teacher transfer V1](../docs/RF_TEACHER_TRANSFER_V1.md) for the first bounded teacher-guided weight search, separate intervention checks and fresh reconstruction. No automatic promotion.

## Portable learned RF skills

[Bundle and compose an acquired specialist](../docs/RF_SKILL_BUNDLE_V1.md). Inspect evidence without Torch; reconstruct and test explicitly on the simulator.
