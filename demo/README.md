# Reference posts

Four small public pages used to test PostPact on GenLayer Studio. They match this brief:

- Mention: `@northbrew`
- Hashtags: `#northbrew`, `#coffee`
- Disclosure: `#ad`
- Minimum days live: 1

| File | Expected result |
| --- | --- |
| `post-pass.md` | every item passes |
| `post-partial.md` | `#coffee` is missing, partial payout |
| `post-fail.md` | `#ad` is missing, no payout |
| `post-noise.md` | `#ad` appears only in comments and related posts, not in the post: no payout |

Raw links look like `https://raw.githubusercontent.com/Mary1270/PostPact/main/demo/post-pass.md`.
