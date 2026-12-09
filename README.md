# PostPact

Escrow for sponsored posts on GenLayer. A brand pays only when the public post meets the brief.

A brand escrows GEN and writes a brief: required mentions, hashtags, disclosure wording and the minimum number of days the post must stay up. A creator accepts with a small bond and later submits the public post link. GenLayer validators fetch the page, an LLM marks each brief item as passed, failed or unverifiable, and the contract pays out by the result.

## What is in the box

| File | Purpose |
| --- | --- |
| `contract.py` | The main contract (`PostPact`) |
| `contract_sandbox.py` | Same contract with the time constants shortened for Studio (generated, never edited by hand) |
| `index.html` | Single-file frontend: create deals, deal pages with checklists, account, test lab |
| `demo/` | Four public reference posts used to test each outcome |
| `tests/` | Offline test suite with a GenLayer SDK stub |
| `tools/make_sandbox.py` | Builds and checks `contract_sandbox.py` |
| `ci/` | `unzip-and-test.yml` workflow file |

## Live deployment

| | |
| --- | --- |
| Contract | `0x8Efdf19eC329d434e20db42C5f79a9716634D3DB` |
| Explorer | https://explorer-studio.genlayer.com/address/0x8Efdf19eC329d434e20db42C5f79a9716634D3DB |
| Network | GenLayer Studio |
| Deployed build | `contract_sandbox.py` |

`contract.py` is the main program. The live deployment above runs `contract_sandbox.py`, which is the same contract with shorter time constants (one "day" lasts 3 minutes), because the full test cycle had to fit in the time available. Only the time constants differ; all logic is identical.

## Flow

1. **Create.** `create_deal` takes the payment (whole GEN) and the brief. A deal can be open to any creator or invite one address.
2. **Accept.** The creator sends a bond (10% of the payment, at least 1 GEN) with `accept_deal`.
3. **Submit.** The creator calls `submit_post` with a public `https://` link before the deadline.
4. **Verify.** After the post has stayed up for the minimum days, anyone calls `verify`. Validators fetch the page and build a checklist.
5. **Appeal.** For a limited window, each side can appeal once with a bond (10% of the payment, at least 1 GEN). The post is fetched again and the checklist re-run. The bond returns only if the new result moves in the appellant's favor; otherwise it goes to the other side.
6. **Finalize.** `finalize` settles the deal. Unaccepted deals refund the brand. Everyone withdraws from their balance with `withdraw`.

## How a post is judged

| Item | How it is decided |
| --- | --- |
| Mention | Exact text found by code, or the model confirms a clear equivalent in the post's own caption |
| Hashtag | Exact hashtag found by code; the model cannot override this |
| Disclosure | Exact wording found by code, or the model confirms wording that clearly says the post is paid or an ad |
| Stays public | Passes when the page shows the post at check time; fails if the page says it was deleted |

Only the post's own caption or body is judged. Before anything is read, the page text is trimmed in code: navigation-only lines are dropped and everything after a comments, replies or related-posts heading is cut, so those sections never reach the model or the exact-text checks. Validators copy that text from the page; the contract accepts it only if it appears verbatim in the fetched page, and every exact-text check runs on it alone. Navigation, menus, comments, related posts and other page text can never pass an item or turn a page into a post. If no post text can be isolated, the page state is `other` and every item is `unverifiable`.

Each item ends as `passed`, `failed` or `unverifiable`. The page text is treated as untrusted data in the prompt. Validators agree when the page state and every item result match; free-text notes are ignored for agreement.

## Payout rules

| Result | Creator receives | Brand receives |
| --- | --- | --- |
| All passed | payment + bond | nothing |
| Some failed, disclosure and stays-public pass | payment x passed / total + bond | the rest of the payment |
| Disclosure or stays-public failed | nothing | payment + bond |
| Some unverifiable, none failed | retry (up to 3 attempts, then the deal is voided) | |
| Voided | bond back | payment back |
| Submitted but never verified within 7 days after verification opens | bond back (void) | payment back |
| No post by the deadline | nothing | payment + bond |
| Nobody accepted by the deadline | | payment back |

## Read-only functions

`get_config`, `get_stats`, `get_accounting`, `get_deal`, `list_deals`, `get_party_deals`, `get_activity`, `get_balance`, `preview_terms`.

`get_accounting` reports the contract balance against what is held in escrow and owed, plus a flows check (everything received equals held + owed + withdrawn). The home page shows it as the "Balanced" line.

## Run the tests

```
python3 -m unittest discover -s tests -t .
PP_CONTRACT=$PWD/contract_sandbox.py python3 -m unittest discover -s tests -t .
python3 tools/make_sandbox.py --check
```

## Deploy and try it

1. Open GenLayer Studio, deploy `contract_sandbox.py` (no constructor arguments) and copy the address.
2. Open `index.html?contract=0xYourAddress`, or paste the address in the wallet menu.
3. Open the **Lab** tab and use the reference posts in `demo/`.

The sandbox build makes one "day" last 3 minutes. `contract.py` is the main program, with real days and a 2-day appeal window.

After deploying, put the address in `DEFAULT_CONTRACT_ADDRESS` near the top of the script in `index.html`. `?contract=0x...` overrides it.

## Upload from a phone

1. Once, in the repository, create `.github/workflows/unzip-and-test.yml` with the content of `ci/unzip-and-test.yml`.
2. Upload the project zip to the repository root on `main`.
3. The workflow unpacks it, removes the zip, and runs all tests against both contract builds. Workflow files inside the zip are skipped on purpose.
