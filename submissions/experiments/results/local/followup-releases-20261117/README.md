# 2026-11-16–17 follow-up Release archive

Four independently versioned releases preserve the register budget diagnostic, matched-operand diagnostic, semantic intervention and RTC fixed-budget follow-up. The [index](release-index.json) gives direct links, asset sizes and SHA-256 values. Each linked manifest lists every member, its original and published hashes, and any path sanitization. Original local artifacts remain unchanged. The matched audit script is a path-sanitized derivative; set local roots to rerun it.

The budget release includes six State trajectories for three existing seed identities. The matched and semantic releases evaluate existing checkpoints; they do not create new training seeds. The RTC release contains one paired seed, 102, plus explicitly identified technical attempts. The historical RTC source ZIP remains unchanged and omits `uv.lock`; the separately included lock was recovered from recorded revision `db205ac` and matches its hash in the recorded source manifest. Earlier register dataset and model assets are referenced by URL and manifest hash in the manifests.

To verify a downloaded release, place its ZIP asset(s), `release-manifest.json`, and `verify_followup_release.py` together and run:

```sh
python verify_followup_release.py --manifest release-manifest.json --assets-dir .
```

All four Releases were downloaded again after upload; their assets, manifests and verifier scripts matched the indexed sizes and hashes, and the downloaded verifier checked every ZIP member. Compare the downloaded manifest and verifier hashes with the index before running. Integrity checks do not reproduce training. Paths inside ZIPs are logical repository-relative paths; local source roots differ by host.

The six-new-seed register replication batch from PR #31 is not part of these releases; its tracked [manifest and summary](../../research-cluster/register-six-seed-replication-20261114/README.md) describe the private backup and its limits.
