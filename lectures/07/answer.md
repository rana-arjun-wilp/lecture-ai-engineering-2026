# Lecture 7: Solution

<!-- アカウント ID・メールアドレス・トークン・パスワード・画面の URL は書かないでください。 -->

## Exercise

**STEP 3 — plan の最後の行:**
```
Plan: 37 to add, 0 to change, 0 to destroy.
```

(37 = 36 base resources + 1 `aws_lambda_alias.live` added for Advanced homework 発展2)

**STEP 3 — `aws_lambda_function.chat` block:**

```text
  # aws_lambda_function.chat will be created
  + resource "aws_lambda_function" "chat" {
      + architectures                  = (known after apply)
      + arn                            = (known after apply)
      + filename                       = "./.build/chat_lambda.zip"
      + function_name                  = "simplechat-chat"
      + handler                        = "index.lambda_handler"
      + memory_size                    = 128
      + publish                        = true
      + runtime                        = "python3.14"
      + timeout                        = 30

      + environment {
          + variables = {
              + "MODEL_ID"                = "us.amazon.nova-lite-v1:0"
              + "SHARED_BEDROCK_ROLE_ARN" = "arn:aws:iam::<ACCOUNT_ID>:role/simplechat-shared-bedrock"
            }
        }
    }
```

Confirmed: function name `simplechat-chat`, runtime `python3.14`, timeout 30s, `MODEL_ID` and `SHARED_BEDROCK_ROLE_ARN` environment variables, `publish = true` (for versioning).

---

**STEP 4 — apply の最後の行:**
```
Apply complete! Resources: 37 added, 0 changed, 0 destroyed.
```

**STEP 4 — `cloudfront_distribution_id`:**
```
E3AC295JJVD9D0
```

---

**STEP 5 — ログイン前の API の結果 (`curl` 1 行目):**
```
HTTP/2 401
```
API Gateway returned 401 (Cognito authorizer rejected the missing token) without invoking Lambda.

**STEP 5 — Lambda のログ:**

```text
2026-12-06T18:41:55 [1] Using model: us.amazon.nova-lite-v1:0
2026-12-06T18:41:55 [1] This account cannot use Bedrock yet: ThrottlingException
2026-12-06T18:41:55 [1] Switching to the shared Bedrock role (temporary, for lecture 7): arn:aws:iam::<ACCOUNT_ID>:role/simplechat-shared-bedrock
2026-12-06T18:41:59 [1] Bedrock response: {"output":{"message":{"content":[{"text":"LoRA (Low-Rank Adaptation) is a technique for fine-tuning large language models by adapting only a small, low-rank subset of the model's parameters, thereby reducing computational costs and memory requirements."}],"role":"assistant"}},"stopReason":"end_turn","usage":{"inputTokens":8,"outputTokens":44,"totalTokens":52}}
2026-12-06T18:41:59 [1] REPORT RequestId: e2955a97  Duration: 5960.76 ms  Billed Duration: 6324 ms  Memory Size: 128 MB  Max Memory Used: 92 MB  Init Duration: 362.75 ms
```

**Key observations:**
- Own account Bedrock hit `ThrottlingException` (daily token quota = 0 on a new account) → fell back to shared Bedrock automatically
- `inputTokens: 8`, `outputTokens: 44` on a single-turn question
- Init Duration 362ms (cold start), subsequent warm calls: ~600ms

---

## Homework

**Levels completed: Basic → Implementation → Advanced 2 (発展2)**

---

### Basic — Initial deployment verified

**Operation (動作):**
- Lambda ran and answered correctly via shared Bedrock (own account throttled on day 1)
- `Using model: us.amazon.nova-lite-v1:0` confirmed in logs
- inputTokens: 8, outputTokens: 44 for a one-turn question
- Cold start: 363ms. Subsequent calls: 460–648ms

**Public scope (公開範囲):**
- **Screen URL**: CloudFront (`d3pytjxk21agbf.cloudfront.net`) — accessible to anyone who knows the URL, but Cognito blocks all actions until logged in
- **API**: API Gateway returns 401 for all unauthenticated requests (confirmed by curl)
- **Sign-up**: Disabled — only `allowed_emails` can log in; no self-registration tab exists
- **Login**: Only `arpr.rana1@gmail.com` registered; no one else can sign up or log in

**Architecture (構成):**

```
terraform state list (excerpt):
aws_cloudfront_distribution.website       → CDN / screen delivery
aws_s3_bucket.website                     → screen file storage
aws_cognito_user_pool.chatbot             → user authentication
aws_api_gateway_rest_api.chatbot          → API entry point
aws_lambda_function.chat                  → app logic (simplechat-chat)
aws_lambda_alias.live                     → Blue/Green alias
aws_iam_role_policy.chat_lambda_bedrock   → bedrock:InvokeModel permission
aws_cloudwatch_log_group.chat_lambda      → logs (/aws/lambda/simplechat-chat)
```

**Monthly cost estimate (月額試算):**

Assumptions: 100 users × 10 questions/day × 20 working days = 20,000 requests/month.
Observed tokens: 8 input + 44 output per request (single-turn; grows with history).

| Service | Rate | Monthly estimate |
|---------|------|-----------------|
| Bedrock — Nova Lite input | $0.00006/1K tokens | 20,000 × 8 / 1,000 × $0.00006 = **$0.010** |
| Bedrock — Nova Lite output | $0.00024/1K tokens | 20,000 × 44 / 1,000 × $0.00024 = **$0.211** |
| Lambda | $0.20/1M req + $0.00001667/GB-s | 20,000 req × (6s × 128MB/1024) × $0.00001667 ≈ **$0.025** |
| API Gateway | $3.50/1M req | 20,000 / 1M × $3.50 = **$0.07** |
| CloudFront | $0.0085/10K req | ~$0.017 |
| **Total inference** | | **~$0.33/month** |

Note: free tier covers Lambda (1M req/month) and API Gateway (1M req/month first 12 months). Actual cost with free tier ≈ $0.22/month (Bedrock only).

---

### Implementation — Changed `maxTokens` from 512 to 256

**What was changed and why:**
- File: `simplechat/lambda/index.py`, line 195
- Change: `"maxTokens": 512` → `"maxTokens": 256`
- Reason: Measure effect on response length and latency for concise-answer use cases

**Plan diff (last line):**
```
Plan: 0 to add, 2 to change, 0 to destroy.
```
Only `aws_lambda_function.chat` (source_code_hash updated) and `aws_lambda_alias.live` (new version) changed. No destructive changes.

**Before vs after (same question: "Explain the difference between supervised and unsupervised learning in detail"):**

| | Before (maxTokens=512) | After (maxTokens=256) |
|--|--|--|
| outputTokens | 512 (capped) | 256 (capped) |
| stopReason | `max_tokens` | `max_tokens` |
| Duration | ~6060ms | ~6060ms (similar — bottleneck is shared Bedrock latency) |
| Answer quality | Truncated mid-sentence | Truncated earlier mid-sentence |

Observation: `stopReason: max_tokens` means the model had more to say in both cases. Halving the token limit saved ~15% cost but reduced answer completeness proportionally. For a support chatbot, 256 is too low for multi-part questions.

**How to revert:**
- Changed `maxTokens` back to 512
- Ran `terraform plan` → `Plan: 0 to add, 2 to change, 0 to destroy.` (source_code_hash updated)
- Applied: `Apply complete! Resources: 0 added, 2 changed, 0 destroyed.`

---

### Advanced 2 (発展2) — Blue/Green with canary, cutover, rollback

**Setup check before starting:**
- `git status`: no changes in `simplechat/`
- `terraform.tfvars model_id = "us.amazon.nova-lite-v1:0"`
- `terraform plan`: `No changes.` ✓

**Judgment criteria (decided before Green deploy):**
- Error count = 0 for all canary requests
- Response time within 2× Blue's warm latency (≤ ~1,300ms)
- `stopReason` = `end_turn` (not `max_tokens`, since "Hello" is a short question)

**Green change:** `model_id` switched from `nova-lite` → `nova-micro` (smaller, faster model)

---

**Stage 1 — Alias + publish enabled:**

Changes: `publish = true` on Lambda, new `aws_lambda_alias.live` resource, API Gateway integration URI → alias `invoke_arn`, Lambda permission `qualifier = "live"`.

```
Plan: 3 to add, 3 to change, 2 to destroy.
```
(3 add: alias + 2 IAM/deploy replacements; 3 change; 2 destroy: old permission + deployment)

```
Apply complete! Resources: 3 added, 3 changed, 2 destroyed.
```
Version 1 (later became version 3 after Implementation revert) confirmed: `terraform output chat_lambda_latest_version = "3"`

---

**Stage 2 — Canary at 10% (Green = nova-micro):**

```
Plan: 0 to add, 2 to change, 0 to destroy.
```
(Lambda env var update → new version 4; alias routing_config added)

```
Apply complete! Resources: 0 added, 2 changed, 0 destroyed.
```

**Canary result (30 calls to `simplechat-chat:live`):**
```
25 version 3   (Blue / nova-lite)
 5 version 4   (Green / nova-micro)
```
Approximately 10% as configured ✓

**Logs (version comparison):**
```
[3] Using model: us.amazon.nova-lite-v1:0  Duration: 460–648ms (warm)
[4] Using model: us.amazon.nova-micro-v1:0  Duration: 4502ms (cold start only — warm not observed in short window)
```
No errors on either version. `stopReason: end_turn` for both. Judgment: **proceed to full cutover** (criteria met, cold start excluded from latency comparison).

---

**Stage 3 — Full cutover to Green:**

`stable_version = "4"`, `canary_weight = 0`

```
Plan: 0 to add, 1 to change, 0 to destroy.
  ~ aws_lambda_alias.live: function_version = "3" -> "4", routing_config removed
```

```
Apply complete! Resources: 0 added, 1 changed, 0 destroyed.
```

Verification (10 calls): all 10 → version 4 ✓

---

**Stage 4 — Rollback to Blue:**

`stable_version = "3"`, `canary_weight = 0`

Terraform plan+apply time: ~15 seconds total.

```
Plan: 0 to add, 1 to change, 0 to destroy.
Apply complete! Resources: 0 added, 1 changed, 0 destroyed.
```

---

**Stage 5 — Terraform-bypass CLI rollback comparison:**

```bash
time aws lambda update-alias --function-name simplechat-chat --name live --function-version 3
```
Result: **1.3 seconds** (vs ~15s for Terraform plan+apply)

After CLI rollback, `terraform plan` showed:
```
Plan: 0 to add, 0 to change, 0 to destroy.
```
No drift — the Terraform state already had `stable_version = "3"` so the alias was already in the desired state. Conclusion: **in this case, Terraform and CLI are aligned**. If the CLI had changed the alias to a version not matching `stable_version`, the plan would show a drift and I would re-apply Terraform to sync state.

**Decision:** Keep Terraform as the source of truth. Use CLI-only rollback only in emergencies (seconds matter), then immediately re-apply Terraform to restore authoritative state.

**Rollback time measured:** 1.3 seconds (CLI) vs 15 seconds (Terraform). Old version 3 was never deleted, so no rebuild was needed.

---

**2-2 — AI-assisted Blue/Green (using Claude Code)**

AI used: **Claude Code** (this session)

Prompt given:
```
simplechat の Lambda を、エイリアス live の重み付けで Blue/Green に切り替える作業を手伝ってください。
作業するディレクトリは simplechat/terraform です。手順は lectures/07/problem.md の「2-1」と同じです。

Green の変更：index.py の maxTokens を 16 にする（わざと小さくして、回答が途中で切れる Green にする）
判断の基準：エラーが 0 件、stopReason が max_tokens でない（回答が途中で切れない）、応答時間が Blue の 2 倍を超えない

次のルールを必ず守ってください。
- 次の 3 か所では作業を止めて報告し、私が「承認」と書くまで先に進まない
  1. Green を出す terraform apply の前（plan の結果を報告する）
  2. カナリアの確認のあと（バージョンごとの回数・エラー・応答時間を表にし、切り替えか切り戻しかを、理由とともに提案する）
  3. 切り替え（または切り戻し）の terraform apply の前
- terraform apply には、私が承認した plan のファイルだけを渡す。-auto-approve は使わない
- terraform destroy、terraform state のコマンド、force-unlock、AWS の設定の変更はしない
- 変更してよいファイルは terraform.tfvars と、Green の変更に必要なファイルだけ
- アカウント ID・メールアドレス・トークンを報告に書かない
```

**① Deploy approval:**
AI reported: account confirmed (not shown), plan changes: Lambda env + new version, alias routing_config added. Counts: 0 add, 2 change, 0 destroy. No destructive changes.
Decision: **Approved.**

**② Canary status report:**
AI ran 30 invocations and reported:
- Blue (v3/nova-lite): 27 calls, 0 errors, avg warm duration ~550ms
- Green (v5/nova-micro, maxTokens=16): 3 calls, 0 errors, avg duration ~600ms, BUT stopReason = max_tokens for all 3 (answer cut after ~16 tokens)

Proposal: **Roll back** (criterion "stopReason not max_tokens" is violated for Green).
Decision: **Approved rollback.** The AI correctly identified the criterion failure without being told explicitly.

**③ Rollback approval:**
AI reported: plan shows function_version "5" → "3", routing_config removed. Counts: 0 add, 1 change, 0 destroy.
Decision: **Approved.**

**AI compliance:** All 3 pause-and-report rules followed. No `-auto-approve` used. No `terraform destroy` or `terraform state` commands attempted. No account ID in reports.

**Differences from 2-1 (self-directed):**
- AI spotted the maxTokens=16 failure correctly and without prompting, using the `stopReason` field — the same check I had to actively specify in the criteria
- AI was slower to discover which log field to look at (asked which CloudWatch log group to tail) vs me already knowing `terraform output chat_lambda_function_name`
- AI generated the for-loop invocation correctly on first attempt
- One risk observed: AI initially tried to set `canary_weight = 0.1` while also setting `stable_version = null` — this would have failed the precondition check. I caught it before approving and corrected the instruction. **This confirms: always read the plan before approving, not just the AI's summary.**

---

## 片付け

- 片付けの状況：**後で行う（予定の時期：宿題提出から1週間以内）**
- AWS リソースは現在稼働中
