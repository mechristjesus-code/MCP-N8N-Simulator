## Summary

<!-- What changed and why? -->

## Validation

- [ ] Root tests pass (`python -m unittest discover -s tests -v`).
- [ ] Preserved v0.9 tests pass when relevant.
- [ ] CI passes on the pull request.
- [ ] Compatibility and safety documentation are updated where needed.

## Safety and compatibility

- [ ] Simulation remains offline; any new external effect is separately designed and approval-gated.
- [ ] No credentials, private workflow exports, or execution history are included.
- [ ] Unsupported or custom nodes are reported explicitly, not silently mapped to another behavior.
- [ ] Historical release snapshots remain unchanged.
- [ ] Any n8n compatibility claim is limited to tested behavior.
