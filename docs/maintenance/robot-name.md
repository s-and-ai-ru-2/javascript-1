# Maintenance: Robot Name (`exercises/practice/robot-name`)

## Canonical Case Status

- **Canonical cases count:** 0
- **Canonical exclusions count:** 0
- **Track test identifiers:** 9 (8 included, 1 excluded)

### Rationale for Zero Canonical Cases

In Exercism's `problem-specifications`, the `robot-name` exercise does not maintain a `canonical-data.json` file. Because robot name generation inherently requires pseudo-randomness, instance-level statefulness, lifetime persistence across reads, collision resistance, and factory resets, standard deterministic inputs and outputs cannot be specified in static JSON fixtures. Consequently, track implementations maintain idiomatic track-specific test suites.

## Test Case Mapping Table

| UUID                                   | Test Identifier                             | Status                       | JavaScript Operation                                             | Rationale & Coverage                                                                                                                                                                                                                                  |
| :------------------------------------- | :------------------------------------------ | :--------------------------- | :--------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `2e527f1c-4906-5a9f-895d-c250698f2c04` | `has a name`                                | Included                     | `robot.name` getter, `RegExp.test` (`/^[A-Z]{2}\d{3}$/`)         | Verifies that a newly instantiated robot is assigned an identifier matching the required format of two uppercase letters followed by three digits.                                                                                                    |
| `075bd829-e244-5d01-bd88-70bc9a56fc0b` | `name is the same each time`                | Included                     | `robot.name === robot.name` (`toEqual`)                          | Validates referential stability and idempotence of the getter; repeated access must return the same string without re-randomizing.                                                                                                                    |
| `dd4f91bb-6a91-5a31-a0be-0fda2bc696a6` | `different robots have different names`     | Included                     | `new Robot().name !== robot.name` (`not.toEqual`)                | Verifies collision avoidance across independent instances; two concurrently created robots must have distinct names.                                                                                                                                  |
| `62b960d4-0d5d-5d86-9ad2-93fbfe1bb260` | `is able to reset the name`                 | Included                     | `robot.reset()`, `robot.name` reassignment                       | Validates factory reset functionality: wiping existing identifier state and generating a new random name matching the schema.                                                                                                                         |
| `394da2c2-ccad-554d-b507-4fc393fcd18e` | `should set a unique name after reset`      | Included                     | `Set.add()`, `Set.size` across 10,000 cycles                     | Rigorously tests collision resistance over 10,000 reset cycles to verify that used names are not reissued prematurely.                                                                                                                                |
| `2d04c048-6fb1-59c6-9fff-5ee9b1e8e252` | `internal name cannot be modified`          | Included                     | Property write attempt `robot.name += '...'`, `expect.toThrow()` | Enforces encapsulation; under ES module strict mode, attempting to assign to a getter-only property throws a `TypeError`.                                                                                                                             |
| `b0f9df22-acf1-5b37-a301-9e5a96f42624` | `new names should not be sequential`        | Included                     | `areSequential(name1, name2)` delta check                        | Confirms that names generated across distinct robot instantiations do not follow predictable arithmetic sequences (e.g. AA000, AA001).                                                                                                                |
| `b191821e-c391-5b93-b5a8-1a72924f4b87` | `names from reset should not be sequential` | Included                     | `areSequential(name1, name2)` delta check after `reset()`        | Confirms that names generated across successive resets of a single robot instance do not follow predictable sequences.                                                                                                                                |
| `5badcff6-3ace-549c-a6cd-c7acf4ca7a0a` | `all the names can be generated`            | Excluded (`include = false`) | Exhaustive permutation generation (676,000 names) in `Set`       | Optional exhaustion test verifying that the full $26 \times 26 \times 10 \times 10 \times 10 = 676{,}000$ space can be produced without exhaustion. Excluded from default runner due to high execution time (~8s) and memory footprint on CI runners. |

## Reference Implementation Details

- **File:** `exercises/practice/robot-name/.meta/proof.ci.js`
- **Algorithm:** Full permutation pre-generation of all 676,000 names combined with a Fisher-Yates shuffle (line 26: `shuffleNames()`). A sequential pointer `shuffledPointer` traverses the pre-shuffled names in $O(1)$ time per name request while guaranteeing zero collisions and exhaustive domain coverage.
- **Static Cleanup:** `Robot.releaseNames()` resets `shuffledPointer = -1`, allowing clean teardown between Jest test cases via `afterEach()`.
- **Learner Stub:** `exercises/practice/robot-name/robot-name.js` remains an unsolved skeleton class.
