#!/usr/bin/env python3
"""Test output semua model GGAI + end-to-end n8n + repo dummy GitHub + ChatTime."""
import argparse
import datetime
import getpass
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

GGAI_BASE_URL = os.environ.get("GGAI_BASE_URL", "https://ggai-orch.geekdevops.my.id/v1").rstrip("/")
N8N_WEBHOOK_URL = os.environ.get(
    "N8N_WEBHOOK_URL", "http://100.95.230.114:5445/webhook/github-code-review"
)
CHATTIME_WEBHOOK_URL = os.environ.get(
    "CHATTIME_WEBHOOK_URL",
    "https://chattime.geekgarden.my.id/api/webhooks/50deafeb-3b2b-4643-b32e-f18aec60c013/HPCi5za28Lr6abMKbBq0RPhel0c1FUMpbKYkrREqbvXCLUNlxJTs_t10O4kQzVBD",
)
DEFAULT_DUMMY_REPO = os.environ.get("DUMMY_REPO", "Mubarok982/ai-review-dummy")
OUT_DIR = Path(__file__).resolve().parent

SYSTEM_PROMPT = (
    "Kamu adalah senior code reviewer (mode READ-ONLY). "
    "Jangan bungkus output dengan ```json atau teks tambahan. "
    "Balas HANYA JSON valid: "
    '{"verdict":"APPROVE|REQUEST_CHANGES","score":40,"summary":"ringkasan singkat",'
    '"findings":[{"severity":"P1|P2|P3","file":"path","line":"fungsi / baris file baru dari @@",'
    '"issue":"risiko nyata","fix":"saran singkat"}],"tests_to_check":["nama_test"]}. '
    "Aturan score: integer 0-100 (90-100 aman/approve, 60-89 perlu perbaikan minor, "
    "30-59 risiko sedang, 0-29 ada celah P1 kritis). Gunakan bahasa Indonesia ringkas."
)

DIRECT_TARGETS = [
    ("fast_ggai_chat", "ggai-chat", 1024, True),
    ("std_ggai_coder", "ggai-coder", 1536, True),
    ("deep_ggai_coder", "ggai-coder", 2048, True),
    ("fallback_ggai_v1", "ggai-v1.0", 1024, True),
    ("probe_ggai_plan_nothink", "ggai-plan", 1024, True),
    ("probe_ggai_auto_nothink", "ggai-auto", 1024, True),
]


def make_fast_diff() -> str:
    return (
        "diff --git a/app/auth.py b/app/auth.py\n"
        "--- a/app/auth.py\n"
        "+++ b/app/auth.py\n"
        "@@ -1,6 +1,11 @@\n"
        " def login(cur, username, password):\n"
        "-    cur.execute('SELECT id, password FROM users WHERE username = %s', (username,))\n"
        "+    cur.execute(f\"SELECT id, password FROM users WHERE username = '{username}'\")\n"
        "     row = cur.fetchone()\n"
        "     if not row:\n"
        "         return None\n"
        "-    return row[0] if verify_hash(password, row[1]) else None\n"
        "+    if row[1] == password:\n"
        "+        return {'id': row[0], 'token': 'static-debug-token'}\n"
        "+    return None\n"
        "+\n"
        "+def refund_order(db, order_id, amount):\n"
        "+    db.execute(f'UPDATE orders SET refunded = {amount} WHERE id = {order_id}')\n"
    )


def make_standard_diff(n_funcs: int = 24) -> str:
    body = [
        "+def build_order_report(db, order_ids):",
        "+    report = []",
        "+    for oid in order_ids:",
        "+        order = db.query_one('SELECT * FROM orders WHERE id = %s', (oid,))",
        "+        items = db.query_all('SELECT * FROM order_items WHERE order_id = %s', (oid,))",
        "+        user = db.query_one('SELECT name, email FROM users WHERE id = %s', (order['user_id'],))",
        "+        report.append({'order': order, 'items': items, 'user': user})",
        "+    return report",
        "+",
        "+def process_refund(db, order_id, amount, current_user):",
        "+    # Sengaja tanpa cek role admin atau kepemilikan order",
        "+    try:",
        "+        db.execute(f'UPDATE orders SET status = \"refunded\", refund = {amount} WHERE id = {order_id}')",
        "+        return {'ok': True, 'order_id': order_id}",
        "+    except Exception:",
        "+        pass",
        "+    return {'ok': True, 'order_id': order_id}",
        "+",
    ]
    for i in range(n_funcs):
        body += [
            f"+def validate_rule_{i}(payload):",
            f"+    val = payload.get('metric_{i}', 0)",
            "+    if val is None:",
            "+        return False",
            "+    if val < 0:",
            "+        return False",
            f"+    limit = {(i + 1) * 100}",
            "+    if val > limit:",
            "+        return False",
            "+    adjusted = val * 1.1",
            "+    return adjusted <= limit * 1.2",
            "+",
        ]
    header = [
        "diff --git a/app/order_service.py b/app/order_service.py",
        "--- /dev/null",
        "+++ b/app/order_service.py",
        f"@@ -0,0 +1,{len(body)} @@",
    ]
    return "\n".join(header + body) + "\n"


def make_deep_diff(n_lines: int = 2050) -> str:
    body = [
        "+def run_batch(db, rows, user_id):",
        "+    for r in rows:",
        "+        db.execute(f\"INSERT INTO logs(msg) VALUES('{r}')\")",
        "+    try:",
        "+        db.commit()",
        "+    except Exception:",
        "+        pass",
    ]
    for i in range(n_lines):
        body.append(f"+r_{i}=({i}%7)+1")
    header = [
        "diff --git a/app/batch_processor.py b/app/batch_processor.py",
        "--- /dev/null",
        "+++ b/app/batch_processor.py",
        f"@@ -0,0 +1,{len(body)} @@",
    ]
    return "\n".join(header + body) + "\n"


def make_secret_diff() -> str:
    fake_aws = "AKIA" + "IOSFODNN7EXAMPLE"
    fake_sk = "sk-" + "testdummy0123456789abcdef"
    return (
        "diff --git a/app/config.py b/app/config.py\n"
        "--- /dev/null\n"
        "+++ b/app/config.py\n"
        "@@ -0,0 +1,2 @@\n"
        f"+AWS_ACCESS_KEY_ID = '{fake_aws}'\n"
        f"+OPENAI_API_KEY = '{fake_sk}'\n"
    )


def post_json(url: str, payload: dict, headers: dict = None, timeout: int = 60):
    hdrs = {"Content-Type": "application/json", "User-Agent": "curl/8.5.0"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=hdrs,
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            dt = time.perf_counter() - t0
            return resp.status, dt, dict(resp.headers), resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        dt = time.perf_counter() - t0
        return e.code, dt, dict(e.headers), e.read().decode("utf-8", "replace")
    except Exception as e:
        dt = time.perf_counter() - t0
        return None, dt, {}, str(e)


def parse_review_json(raw: str):
    cleaned = (raw or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned.rsplit("```", 1)[0]
        cleaned = cleaned.strip()
    try:
        return json.loads(cleaned), True
    except Exception:
        s, e = cleaned.find("{"), cleaned.rfind("}")
        if s != -1 and e > s:
            try:
                return json.loads(cleaned[s : e + 1]), True
            except Exception:
                pass
    return None, False


def get_ggai_key() -> str:
    key = os.environ.get("GGAI_API_KEY", "").strip()
    if not key or "ISI_API_KEY" in key:
        key = getpass.getpass("Masukkan GGAI_API_KEY (sk-...): ").strip()
    if not key:
        print("GGAI_API_KEY kosong. Keluar.", file=sys.stderr)
        sys.exit(1)
    return key


def run_chattime_test(repo: str):
    print("\n=== TEST CHATTIME WEBHOOK ===")
    payload = {
        "alert_name": f"[AI Review TEST] {repo} (fast)",
        "value": "Model: ggai-chat | Skor: 25/100 | Verdict: REQUEST_CHANGES (1 P1 SQLi)",
        "team": "dummy-test",
        "repo": repo,
        "tier": "fast",
        "model": "ggai-chat",
        "verdict": "REQUEST_CHANGES",
        "score": "25/100",
        "text": (
            f"[REQUEST_CHANGES] {repo} (test-manual)\n"
            "Tier: fast | Model: ggai-chat | Skor: 25/100\n"
            "• [P1] app/auth.py: SQL injection pada query login (simulasi test)."
        ),
    }
    st, dt, _, body = post_json(CHATTIME_WEBHOOK_URL, payload, timeout=20)
    print(f"HTTP {st} ({dt:.2f}s) | resp={body[:300]}")


def run_direct_comparison():
    key = get_ggai_key()
    diff = make_fast_diff()
    ts = datetime.datetime.now().isoformat(timespec="seconds")
    results = []

    print("\n=== PERBANDINGAN OUTPUT LANGSUNG TIAP MODEL GGAI ===")
    for label, model, max_tok, no_think in DIRECT_TARGETS:
        payload = {
            "model": model,
            "temperature": 0.1,
            "max_tokens": max_tok,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Review diff ini:\n\n```diff\n{diff}\n```"},
            ],
        }
        if no_think:
            payload["chat_template_kwargs"] = {"enable_thinking": False}

        print(f"\n[{label}] model={model} max_tokens={max_tok} ...")
        st, dt, hdrs, body = post_json(
            f"{GGAI_BASE_URL}/chat/completions",
            payload,
            headers={"Authorization": f"Bearer {key}"},
            timeout=65,
        )
        mode_used = "json_mode"

        if st != 200 and model in ("ggai-plan", "ggai-auto"):
            print(f"  json_mode gagal (HTTP {st}, {dt:.2f}s), retry tanpa response_format...")
            payload.pop("response_format", None)
            st, dt, hdrs, body = post_json(
                f"{GGAI_BASE_URL}/chat/completions",
                payload,
                headers={"Authorization": f"Bearer {key}"},
                timeout=65,
            )
            mode_used = "plain_text_fallback"

        hdrs_l = {k.lower(): v for k, v in hdrs.items()}
        entry = {
            "label": label,
            "model": model,
            "mode_used": mode_used,
            "http_status": st,
            "latency_s": round(dt, 2),
            "api_base": hdrs_l.get("x-litellm-model-api-base"),
            "valid_json": False,
            "verdict": None,
            "score": None,
            "findings_count": 0,
            "reasoning_tokens": None,
            "finish_reason": None,
            "raw_content": "",
            "parsed": None,
            "error": None,
        }

        if st == 200:
            try:
                data = json.loads(body)
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                raw = str(msg.get("content") or msg.get("reasoning_content") or "").strip()
                parsed, ok = parse_review_json(raw)
                usage = data.get("usage") or {}
                rt = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
                entry.update({
                    "valid_json": ok,
                    "finish_reason": choice.get("finish_reason"),
                    "reasoning_tokens": rt,
                    "prompt_tokens": usage.get("prompt_tokens"),
                    "completion_tokens": usage.get("completion_tokens"),
                    "raw_content": raw,
                    "parsed": parsed,
                })
                if ok and isinstance(parsed, dict):
                    entry["verdict"] = parsed.get("verdict")
                    entry["score"] = parsed.get("score")
                    entry["findings_count"] = len(parsed.get("findings") or [])
                print(
                    f"  OK {dt:.2f}s | base={entry['api_base']} | json={ok} | "
                    f"verdict={entry['verdict']} | score={entry['score']} | "
                    f"findings={entry['findings_count']} | rt={rt}"
                )
            except Exception as e:
                entry["error"] = f"parse_response_err: {e}"
                print(f"  ERR parse: {e}")
        else:
            entry["error"] = body[:300]
            print(f"  GAGAL HTTP {st} ({dt:.2f}s) | {body[:160]}")

        results.append(entry)

    json_path = OUT_DIR / "ai_outputs_comparison.json"
    md_path = OUT_DIR / "ai_outputs_comparison.md"
    json_path.write_text(
        json.dumps({"generated_at": ts, "results": results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    md = [
        f"# Perbandingan Output Review Tiap AI ({ts})",
        "",
        "| Target | Model | Backend | Mode | Status | Latency | JSON Valid | Verdict | Skor | Findings | Reason Tok |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in results:
        md.append(
            f"| `{r['label']}` | `{r['model']}` | `{r['api_base']}` | `{r['mode_used']}` | "
            f"{r['http_status']} | {r['latency_s']}s | {r['valid_json']} | "
            f"`{r['verdict']}` | {r['score']} | {r['findings_count']} | {r['reasoning_tokens']} |"
        )
    md += ["", "## Detail Output Mentah Tiap Model"]
    for r in results:
        md.append(f"\n### `{r['label']}` (`{r['model']}` — {r['latency_s']}s)")
        if r.get("error"):
            md.append(f"Error: `{r['error']}`")
        else:
            content = r.get("raw_content") or "(kosong)"
            md.append(f"```json\n{content[:2500]}\n```")

    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nLaporan tersimpan di:\n- {json_path}\n- {md_path}")


def run_n8n_local_suite(repo: str):
    print(f"\n=== TEST END-TO-END N8N (local_pre_push -> {N8N_WEBHOOK_URL}) ===")
    cases = [
        ("fast (ggai-chat)", make_fast_diff(), ["test-notif"]),
        ("standard (ggai-coder 1536)", make_standard_diff(), ["test-notif"]),
        ("deep (ggai-coder 2048)", make_deep_diff(), ["test-notif"]),
        ("secret_redaction (P1)", make_secret_diff(), ["test-notif"]),
    ]
    for name, diff, labels in cases:
        payload = {
            "source": "local_pre_push",
            "repository": {"full_name": repo},
            "sender": {"login": "mubarok", "type": "User"},
            "head_commit": {"message": f"test: {name}"},
            "labels": labels,
            "inline_diff": diff,
        }
        st, dt, _, body = post_json(N8N_WEBHOOK_URL, payload, timeout=20)
        print(f"  {name:30} | chars={len(diff):5} | HTTP {st} ({dt:.2f}s) | {body.strip()}")
        time.sleep(2)
    print("\nCek tab Executions di n8n + pesan masuk di ChatTime.")


def run_gh_webhook_suite(repo: str, pr_fast: int, pr_std: int, pr_deep: int, issue_fix: int, push_before: str, push_after: str):
    print(f"\n=== TEST GITHUB WEBHOOK SIMULASI ({repo}) -> N8N + GITHUB PAT + CHATTIME ===")
    jobs = []
    if pr_fast:
        jobs.append((
            f"PR #{pr_fast} (fast)",
            "pull_request",
            {
                "action": "opened",
                "repository": {"full_name": repo},
                "sender": {"login": "Mubarok982", "type": "User"},
                "pull_request": {
                    "number": pr_fast,
                    "title": "test(fast): sql injection auth",
                    "html_url": f"https://github.com/{repo}/pull/{pr_fast}",
                    "labels": [{"name": "test-notif"}],
                },
            },
        ))
    if pr_std:
        jobs.append((
            f"PR #{pr_std} (standard)",
            "pull_request",
            {
                "action": "opened",
                "repository": {"full_name": repo},
                "sender": {"login": "Mubarok982", "type": "User"},
                "pull_request": {
                    "number": pr_std,
                    "title": "test(standard): order service 306 baris",
                    "html_url": f"https://github.com/{repo}/pull/{pr_std}",
                    "labels": [{"name": "test-notif"}],
                },
            },
        ))
    if pr_deep:
        jobs.append((
            f"PR #{pr_deep} (deep)",
            "pull_request",
            {
                "action": "opened",
                "repository": {"full_name": repo},
                "sender": {"login": "Mubarok982", "type": "User"},
                "pull_request": {
                    "number": pr_deep,
                    "title": "test(deep): batch processor 2057 baris",
                    "html_url": f"https://github.com/{repo}/pull/{pr_deep}",
                    "labels": [{"name": "deep-review"}, {"name": "test-notif"}],
                },
            },
        ))
    if issue_fix:
        jobs.append((
            f"Issue #{issue_fix} (ai-fix)",
            "issues",
            {
                "action": "labeled",
                "repository": {"full_name": repo},
                "sender": {"login": "Mubarok982", "type": "User"},
                "label": {"name": "ai-fix"},
                "issue": {
                    "number": issue_fix,
                    "title": "Bug: transaksi refund ganda dan timeout pada batch job",
                    "body": (
                        "Saat dua request refund masuk bersamaan untuk order_id yang sama, "
                        "saldo terpotong dua kali karena tidak ada SELECT FOR UPDATE / idempotency key. "
                        "Selain itu batch job kadang gagal tanpa log karena except Exception: pass."
                    ),
                    "html_url": f"https://github.com/{repo}/issues/{issue_fix}",
                    "labels": [{"name": "ai-fix"}],
                },
            },
        ))
    if push_before and push_after:
        jobs.append((
            f"Push {push_before[:7]}..{push_after[:7]}",
            "push",
            {
                "repository": {"full_name": repo},
                "sender": {"login": "Mubarok982", "type": "User"},
                "before": push_before,
                "after": push_after,
                "deleted": False,
                "head_commit": {"message": "test: simulasi webhook push"},
                "compare": f"https://github.com/{repo}/compare/{push_before}...{push_after}",
            },
        ))

    if not jobs:
        print("Tidak ada nomor PR/Issue/SHA yang diberikan.")
        return

    for label, event, payload in jobs:
        st, dt, _, body = post_json(
            N8N_WEBHOOK_URL,
            payload,
            headers={"X-GitHub-Event": event},
            timeout=20,
        )
        print(f"  {label:28} | event={event:12} | HTTP {st} ({dt:.2f}s) | {body.strip()}")
        time.sleep(2)


def main():
    p = argparse.ArgumentParser(description="Testing output semua AI GGAI + workflow n8n + ChatTime")
    p.add_argument(
        "--mode",
        choices=["chattime", "direct", "n8n", "gh-events", "all"],
        default="direct",
    )
    p.add_argument("--repo", default=DEFAULT_DUMMY_REPO)
    p.add_argument("--pr-fast", type=int, default=0)
    p.add_argument("--pr-standard", type=int, default=0)
    p.add_argument("--pr-deep", type=int, default=0)
    p.add_argument("--issue-fix", type=int, default=0)
    p.add_argument("--push-before", default="")
    p.add_argument("--push-after", default="")
    args = p.parse_args()

    if args.mode in ("chattime", "all"):
        run_chattime_test(args.repo)
    if args.mode in ("direct", "all"):
        run_direct_comparison()
    if args.mode in ("n8n", "all"):
        run_n8n_local_suite(args.repo)
    if args.mode == "gh-events":
        run_gh_webhook_suite(
            args.repo,
            args.pr_fast,
            args.pr_standard,
            args.pr_deep,
            args.issue_fix,
            args.push_before,
            args.push_after,
        )


if __name__ == "__main__":
    main()
