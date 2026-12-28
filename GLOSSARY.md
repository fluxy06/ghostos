# GhostOS | proof vocabulary

**HOST result**: Evidence from a development machine about a design, fixture or tool. It cannot certify an operating-system milestone.

**Guest result**: Evidence produced by the project kernel or its own user-space processes in an identified VM run.

**Cold trial**: One boot attempt starting from a fresh machine process, clean firmware state and an empty evidence stream.

**Build ID**: Identity of the inputs used to produce one build, distinct from both the source revision and the packaged image digest.

**Capability**: Authority to perform specified operations on one object, held by a particular principal. A path or message field is not authority.

**Action grant**: A short-lived, single-use authorization for one reviewed change under a specific identity and object version.

**Isolation proof**: Evidence that a fault or forbidden request is contained while unrelated work continues. It is not a boot proof.
