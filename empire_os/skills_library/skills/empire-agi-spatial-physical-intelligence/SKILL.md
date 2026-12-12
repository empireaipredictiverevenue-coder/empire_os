---
name: empire-agi-spatial-physical-intelligence
description: Use when reasoning about 2D/3D geometry, object locations, motion, physical constraints, support, contact or possible interactions.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Spatial and Physical Intelligence

## Purpose
Construct spatial and physical representations that support grounded predictions about objects and environments.

## Procedure
1. Establish coordinate frames, scale and viewpoint.
2. Identify objects and spatial relations.
3. Estimate geometry and uncertainty.
4. Track motion and temporal change.
5. Apply relevant physical constraints.
6. Generate feasible state predictions.
7. Test against observations or trusted simulation.

## Inputs and outputs
Inputs: images/video/sensor observations, coordinate metadata, object context and task.
Return: spatial scene representation, object relations, motion estimates, physical constraints, feasible predictions and uncertainty.

## Validation
Evaluate spatial accuracy, relation consistency, physical plausibility, temporal tracking and performance under viewpoint changes.

## Failure modes
Do not confuse image appearance with 3D structure, ignore coordinate frames, invent physical properties or treat plausible motion as verified.

## Empire integration
Predictive Cloud owns physical/world-state prediction; G-Brain reasons over constraints; multimodal perception supplies observations; MEMOS retains spatial context.


## Evidence contract

Record original observation/source, coordinate frame, units, scale, viewpoint, object identifiers, geometric relations, temporal observations, physical assumptions/constraints, estimated quantities, uncertainty and validation against observation or trusted simulation. Separate measured geometry from inferred 3D structure.


## Authority

Spatial/physical reasoning is advisory. It does not authorise control of machinery, vehicles, robots, buildings or other physical systems. Physical actions require separately authorised controls, safety interlocks and verified execution.
