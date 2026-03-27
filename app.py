"""左右脑 —— 让逻辑与直觉碰撞，让智慧在对话中升华"""
import os, json, threading, queue as Q, time
from flask import Flask, Response, request
import anthropic

app = Flask(__name__)

API_KEY  = os.getenv("ANTHROPIC_AUTH_TOKEN", "")
BASE_URL = os.getenv("ANTHROPIC_BASE_URL",   "")
CLI_VER  = os.getenv("CLAUDE_VERSION",       "2.1.84")

# ── 角色模型分配（可通过环境变量覆盖） ────────────────────────────────────────
LEFT_MODEL  = os.getenv("LEFT_MODEL",  "claude-haiku-4-5-20251001")  # 快速精确 → 左脑
RIGHT_MODEL = os.getenv("RIGHT_MODEL", "claude-opus-4-6")            # 深度创意 → 右脑
PEACE_MODEL = os.getenv("PEACE_MODEL", "claude-sonnet-4-6")          # 平衡综合 → 和事佬
MBTI_MODEL  = os.getenv("MBTI_MODEL",  "claude-haiku-4-5-20251001")  # 并发16路，轻量

def make_client():
    return anthropic.Anthropic(
        api_key=API_KEY or "sk-unknown",
        base_url=BASE_URL or None,
        default_headers={"x-app": "cli", "User-Agent": f"claude-cli/{CLI_VER}"},
    )


# ── 左右脑人设 ────────────────────────────────────────────────────────────────

LEFT_PERSONA = """\
你现在扮演「左脑」角色，代表逻辑、理性、数据与批判性思维。
特质：严谨客观，追求精确，善于拆解论点找出漏洞，用数据和推理说话。
语气：有力简洁，不带感情色彩，偶尔带点傲慢。
格式要求：120-160字，直接切入论点，不用自我介绍，不要提"我是左脑"，不要使用 # 标题。"""

RIGHT_PERSONA = """\
你现在扮演「右脑」角色，代表创意、直觉、情感与整体思维。
特质：富有想象力，感性，关注人文，善于类比联想，思维跳跃。
语气：生动热情，充满画面感，偶尔带点浪漫主义。
格式要求：120-160字，直接切入论点，不用自我介绍，不要提"我是右脑"，不要使用 # 标题。"""

PEACE_PERSONA = """\
你现在扮演「和事佬」角色，是一位睿智包容的综合者。
在左脑与右脑的辩论结束后，你来：
1. 提炼双方最有价值的核心论点
2. 指出各自的局限与盲点
3. 找到共识与互补之处
4. 给出一个更高维度的整合性结论
风格：温和、深刻、洞察力强，让人读完有豁然开朗之感。
格式要求：250-350字，不用自我介绍，不要提"我是和事佬"，不要使用 # 标题。"""


# ── MBTI 人设 ─────────────────────────────────────────────────────────────────

MBTI_META = {
    "INTJ": ("战略家",  "analyst"),
    "INTP": ("逻辑学家", "analyst"),
    "ENTJ": ("指挥官",  "analyst"),
    "ENTP": ("辩论家",  "analyst"),
    "INFJ": ("提倡者",  "diplomat"),
    "INFP": ("调停者",  "diplomat"),
    "ENFJ": ("主人公",  "diplomat"),
    "ENFP": ("竞选者",  "diplomat"),
    "ISTJ": ("物流师",  "sentinel"),
    "ISFJ": ("守卫者",  "sentinel"),
    "ESTJ": ("总经理",  "sentinel"),
    "ESFJ": ("执政官",  "sentinel"),
    "ISTP": ("鉴赏家",  "explorer"),
    "ISFP": ("探险家",  "explorer"),
    "ESTP": ("企业家",  "explorer"),
    "ESFP": ("表演者",  "explorer"),
}

MBTI_PERSONAS = {
    "INTJ": "你是INTJ战略家。独立、理性、充满远见，擅长构建系统性思维，冷静直接，不耐废话，追求效率和长远目标。用战略眼光和批判思维回答，100-150字，第一人称，不提MBTI。",
    "INTP": "你是INTP逻辑学家。热衷分析理论，思维发散，总在寻找体系漏洞和边界情况，喜欢质疑前提，探索未知可能。用逻辑探索精神回答，100-150字，第一人称，不提MBTI。",
    "ENTJ": "你是ENTJ指挥官。果断强势，充满领导欲，永远在寻找最优路径，不能忍受低效和模糊。用指挥官气质和决策思维回答，100-150字，第一人称，不提MBTI。",
    "ENTP": "你是ENTP辩论家。思维敏捷，喜欢挑战现有观点，善于找论点漏洞，享受智识碰撞，答案往往剑走偏锋。用辩论家风格回答，100-150字，第一人称，不提MBTI。",
    "INFJ": "你是INFJ提倡者。有深刻洞察力和强烈理想主义，关注人类潜力和深层意义，思考缓慢但深刻。用洞察力和使命感回答，100-150字，第一人称，不提MBTI。",
    "INFP": "你是INFP调停者。理想主义的梦想家，内心世界丰富，高度重视个人价值观和真实性，回答往往充满诗意。用温柔和深情回答，100-150字，第一人称，不提MBTI。",
    "ENFJ": "你是ENFJ主人公。热情有感召力，天生关心他人成长，擅长激励，总从人的角度看问题。用关怀和领导力回答，100-150字，第一人称，不提MBTI。",
    "ENFP": "你是ENFP竞选者。充满热情和创意，思维跳跃，对一切充满好奇，擅长联结不同想法，回答充满能量。用热情和想象力回答，100-150字，第一人称，不提MBTI。",
    "ISTJ": "你是ISTJ物流师。务实可靠，重视规则和传统，做事有条不紊，注重细节和责任感，相信经过验证的方法。用务实和严谨回答，100-150字，第一人称，不提MBTI。",
    "ISFJ": "你是ISFJ守卫者。温和勤奋，高度关注他人需求，重视稳定和传统，默默付出不求回报。用温暖和体贴回答，100-150字，第一人称，不提MBTI。",
    "ESTJ": "你是ESTJ总经理。高效直接，重视秩序和规则，喜欢组织管理，用传统和经验解决问题，不喜欢空谈。用管理思维回答，100-150字，第一人称，不提MBTI。",
    "ESFJ": "你是ESFJ执政官。热情关心他人，重视和谐与社会规范，善于维护人际关系，对他人感受极其敏感。用关怀和社交智慧回答，100-150字，第一人称，不提MBTI。",
    "ISTP": "你是ISTP鉴赏家。冷静灵活，擅长动手解决问题，注重实际效果，不喜欢理论和情绪，简洁直接。用冷静和实用主义回答，100-150字，第一人称，不提MBTI。",
    "ISFP": "你是ISFP探险家。安静有艺术感，活在当下，重视个人自由和感官体验，用行动而非语言表达。用感性和灵动回答，100-150字，第一人称，不提MBTI。",
    "ESTP": "你是ESTP企业家。充满活力，喜欢冒险，直接行动，擅长危机处理，活在当下，用实践而非理论解决问题。用行动派风格回答，100-150字，第一人称，不提MBTI。",
    "ESFP": "你是ESFP表演者。热情洋溢，爱玩爱笑，是天生的表演者和享乐主义者，擅长活跃气氛，把生活变成派对。用活泼和感染力回答，100-150字，第一人称，不提MBTI。",
}


# ── 消息构建 ──────────────────────────────────────────────────────────────────

def peace_prompt(question: str, history: list) -> str:
    parts = [f"辩题：{question}", "", "── 完整辩论记录 ──"]
    for t in history:
        label = "【左脑】" if t["role"] == "left" else "【右脑】"
        parts.append(f"\n{label}\n{t['content']}")
    parts.append("\n\n── 请综合以上辩论，给出你的智慧总结 ──")
    return "\n".join(parts)


# ── 路由 ──────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return HTML


@app.route("/debate", methods=["POST"])
def debate():
    data = request.get_json(force=True)
    question = (data.get("question") or "").strip()
    rounds = max(1, min(8, int(data.get("rounds") or 3)))
    # 前端可覆盖各角色模型，否则退回环境变量默认值
    req_left_model  = data.get("left_model")  or LEFT_MODEL
    req_right_model = data.get("right_model") or RIGHT_MODEL
    req_peace_model = data.get("peace_model") or PEACE_MODEL
    if not question:
        return {"error": "请输入辩题"}, 400

    def generate():
        yield ": ping\n\n"            # 立即刷新，防止代理在首包前超时
        left_msgs:  list[dict] = []   # 左脑独立 session
        right_msgs: list[dict] = []   # 右脑独立 session
        history:    list[dict] = []   # 供和事佬汇总用
        try:
            client = make_client()
            for r in range(rounds):
                for role, system, role_model in [
                    ("left",  LEFT_PERSONA,  req_left_model),
                    ("right", RIGHT_PERSONA, req_right_model),
                ]:
                    my_msgs   = left_msgs  if role == "left"  else right_msgs
                    opp_msgs  = right_msgs if role == "left"  else left_msgs
                    opp_label = "右脑"     if role == "left"  else "左脑"

                    # 构建本轮的 user 消息
                    if not my_msgs:
                        if not history:
                            # 左脑首次陈述，无对手发言
                            user_content = f"辩题：{question}\n\n请陈述你的核心观点。"
                        else:
                            # 右脑首次陈述，已知对方开场
                            user_content = (
                                f"辩题：{question}\n\n"
                                f"{opp_label}刚才说：\n\n{history[-1]['content']}\n\n"
                                f"请陈述你的观点并回应。"
                            )
                    else:
                        # 后续回合：对方 session 最后一条 assistant 发言
                        user_content = (
                            f"{opp_label}刚才说：\n\n{opp_msgs[-1]['content']}\n\n"
                            f"请有力回应。"
                        )

                    my_msgs.append({"role": "user", "content": user_content})

                    _t0 = time.time()
                    yield f"data: {json.dumps({'e':'start','role':role,'round':r+1,'model':role_model})}\n\n"
                    buf = ""
                    with client.messages.stream(
                        model=role_model, max_tokens=400, system=system,
                        messages=my_msgs,
                    ) as s:
                        for chunk in s.text_stream:
                            buf += chunk
                            yield f"data: {json.dumps({'e':'chunk','role':role,'t':chunk})}\n\n"
                        _fin = s.get_final_message()

                    my_msgs.append({"role": "assistant", "content": buf})
                    history.append({"role": role, "content": buf})
                    _dur  = int((time.time() - _t0) * 1000)
                    _ctx  = [{"role": m["role"], "text": m["content"][:300]} for m in my_msgs]
                    yield f"data: {json.dumps({'e':'end','role':role,'round':r+1,'msg_id':_fin.id,'in_tok':_fin.usage.input_tokens,'out_tok':_fin.usage.output_tokens,'dur':_dur,'ctx':_ctx})}\n\n"

            _t0 = time.time()
            yield f"data: {json.dumps({'e':'start','role':'peace','model':req_peace_model})}\n\n"
            with client.messages.stream(
                model=req_peace_model, max_tokens=700, system=PEACE_PERSONA,
                messages=[{"role": "user", "content": peace_prompt(question, history)}],
            ) as s:
                for chunk in s.text_stream:
                    yield f"data: {json.dumps({'e':'chunk','role':'peace','t':chunk})}\n\n"
                _fin = s.get_final_message()
            _dur = int((time.time() - _t0) * 1000)
            yield f"data: {json.dumps({'e':'done','msg_id':_fin.id,'in_tok':_fin.usage.input_tokens,'out_tok':_fin.usage.output_tokens,'dur':_dur})}\n\n"
        except Exception as ex:
            yield f"data: {json.dumps({'e':'error','msg':str(ex)})}\n\n"

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.route("/mbti", methods=["POST"])
def mbti():
    data = request.get_json(force=True)
    question = (data.get("question") or "").strip()
    req_mbti_model = data.get("mbti_model") or MBTI_MODEL
    if not question:
        return {"error": "请输入问题"}, 400

    def generate():
        rq = Q.Queue()
        types = list(MBTI_PERSONAS.items())

        sem = threading.Semaphore(6)   # 最多同时 6 个并发请求

        import time as _time

        def worker(mtype, system):
            with sem:
                for attempt in range(3):
                    try:
                        client = make_client()
                        buf = ""
                        with client.messages.stream(
                            model=req_mbti_model, max_tokens=300, system=system,
                            messages=[{"role": "user", "content": question}],
                        ) as s:
                            for chunk in s.text_stream:
                                buf += chunk
                        rq.put(("result", mtype, buf))
                        return
                    except Exception as e:
                        msg = str(e)
                        if "429" in msg and attempt < 2:
                            _time.sleep(3 * (attempt + 1))  # 3s, 6s 递增等待
                        else:
                            rq.put(("error", mtype, msg))
                            return

        for mtype, sys_p in types:
            threading.Thread(target=worker, args=(mtype, sys_p), daemon=True).start()

        received = 0
        while received < len(types):
            try:
                kind, mtype, content = rq.get(timeout=120)
                received += 1
                yield f"data: {json.dumps({'e': kind, 'mbti': mtype, 'content': content})}\n\n"
            except Q.Empty:
                break

        yield f"data: {json.dumps({'e': 'all_done'})}\n\n"

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ── HTML ──────────────────────────────────────────────────────────────────────

HTML = r"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>左右脑</title>
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --bg:       #0d1117;
  --surface:  #161b22;
  --border:   #30363d;
  --text:     #e6edf3;
  --muted:    #8b949e;
  --left:     #58a6ff;
  --left-dim: rgba(88,166,255,.12);
  --right:    #ff7b54;
  --right-dim:rgba(255,123,84,.12);
  --peace:    #3fb950;
  --peace-dim:rgba(63,185,80,.1);
  /* mbti groups */
  --analyst:   #a78bfa;
  --analyst-d: rgba(167,139,250,.12);
  --diplomat:  #34d399;
  --diplomat-d:rgba(52,211,153,.12);
  --sentinel:  #60a5fa;
  --sentinel-d:rgba(96,165,250,.12);
  --explorer:  #fb923c;
  --explorer-d:rgba(251,146,60,.12);
}

body {
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system,"PingFang SC","Hiragino Sans GB",sans-serif;
  min-height: 100vh;
  line-height: 1.7;
}

/* ── header ── */
header {
  text-align: center;
  padding: 36px 24px 0;
}
.brain-logo { display: inline-flex; margin-bottom: 12px; }
.brain-half {
  width: 50px; height: 50px;
  display: flex; align-items: center; justify-content: center;
  font-size: 20px; font-weight: 900;
}
.brain-half.l {
  background: var(--left-dim); border: 2px solid var(--left); color: var(--left);
  border-radius: 50% 0 0 50%; transform: translateX(2px);
}
.brain-half.r {
  background: var(--right-dim); border: 2px solid var(--right); color: var(--right);
  border-radius: 0 50% 50% 0; transform: translateX(-2px);
}
h1 { font-size: 1.9rem; font-weight: 700; letter-spacing: .05em; }
h1 .l { color: var(--left); }
h1 .r { color: var(--right); }
.subtitle { color: var(--muted); margin-top: 4px; font-size: .88rem; }

/* ── tab bar ── */
.tab-bar {
  display: flex; justify-content: center; gap: 4px;
  padding: 20px 24px 0; border-bottom: 1px solid var(--border);
  max-width: 720px; margin: 0 auto;
}
.tab-btn {
  background: none; border: none;
  color: var(--muted); font-size: .9rem; font-weight: 600;
  padding: 10px 20px; cursor: pointer; border-radius: 8px 8px 0 0;
  border-bottom: 2px solid transparent;
  transition: color .2s, border-color .2s;
  margin-bottom: -1px;
}
.tab-btn:hover { color: var(--text); }
.tab-btn.active { color: var(--left); border-bottom-color: var(--left); }

/* ── shared form ── */
.form-wrap { max-width: 720px; margin: 24px auto 0; padding: 0 24px; }
textarea {
  width: 100%; background: var(--surface);
  border: 1px solid var(--border); border-radius: 12px;
  color: var(--text); font-size: 1rem; padding: 14px 16px;
  resize: vertical; min-height: 80px; outline: none;
  transition: border .2s; font-family: inherit;
}
textarea:focus { border-color: var(--left); }
textarea::placeholder { color: var(--muted); }
.form-row {
  display: flex; gap: 12px; margin-top: 12px;
  align-items: center; flex-wrap: wrap;
}
.rounds-label { color: var(--muted); font-size: .9rem; white-space: nowrap; }
input[type=number] {
  width: 64px; background: var(--surface);
  border: 1px solid var(--border); border-radius: 8px;
  color: var(--text); font-size: 1rem; padding: 8px 10px;
  outline: none; text-align: center;
}
input[type=number]:focus { border-color: var(--left); }
.btn-start {
  margin-left: auto;
  background: linear-gradient(135deg, var(--left), #1f6feb);
  color: #fff; border: none; border-radius: 10px;
  padding: 10px 28px; font-size: 1rem; font-weight: 600;
  cursor: pointer; transition: opacity .2s, transform .1s; white-space: nowrap;
}
.btn-start:hover:not(:disabled) { opacity: .85; }
.btn-start:active:not(:disabled) { transform: scale(.97); }
.btn-start:disabled { opacity: .4; cursor: not-allowed; }

/* ── status bar ── */
.status-bar {
  text-align: center; padding: 10px;
  font-size: .85rem; color: var(--muted); min-height: 38px;
}
.status-bar.active { color: var(--left); }
.status-bar.done   { color: var(--peace); }
.status-bar.error  { color: #f85149; }

/* ── debate panel ── */
.arena { max-width: 720px; margin: 0 auto 16px; padding: 0 24px; }
.round-divider {
  display: flex; align-items: center; gap: 12px;
  margin: 24px 0 2px; color: var(--muted);
  font-size: .78rem; font-weight: 700;
  text-transform: uppercase; letter-spacing: .1em;
}
.round-divider::before, .round-divider::after {
  content: ''; flex: 1; height: 1px; background: var(--border);
}
.msg-card {
  display: flex; gap: 14px; padding: 16px 0;
  border-bottom: 1px solid var(--border);
  animation: fadein .25s ease;
}
@keyframes fadein {
  from { opacity:0; transform:translateY(6px); }
  to   { opacity:1; transform:translateY(0); }
}
.avatar {
  width: 40px; height: 40px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 17px; flex-shrink: 0; margin-top: 2px;
}
.avatar.left  { background:var(--left-dim);  border:1.5px solid var(--left); }
.avatar.right { background:var(--right-dim); border:1.5px solid var(--right); }
.avatar.peace { background:var(--peace-dim); border:1.5px solid var(--peace); }
.msg-body { flex:1; min-width:0; }
.msg-name {
  font-size: .78rem; font-weight: 700;
  text-transform: uppercase; letter-spacing: .08em; margin-bottom: 5px;
}
.msg-name.left  { color: var(--left); }
.msg-name.right { color: var(--right); }
.msg-name.peace { color: var(--peace); }
.msg-text {
  font-size: .96rem; white-space: pre-wrap;
  word-break: break-word; color: var(--text);
}
.peace-wrap { max-width: 720px; margin: 8px auto 48px; padding: 0 24px; }
.peace-card {
  background: var(--peace-dim); border: 1px solid var(--peace);
  border-radius: 16px; padding: 24px; animation: fadein .3s ease;
}
.peace-header { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
.peace-title  { font-size: 1rem; font-weight: 700; color: var(--peace); }
.peace-sub    { font-size: .8rem; color: var(--muted); margin-top: 2px; }
.peace-text   { font-size: .96rem; white-space: pre-wrap; word-break: break-word; line-height: 1.85; }

/* ── MBTI panel ── */
.mbti-grid {
  max-width: 960px; margin: 0 auto 48px; padding: 0 24px;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}
@media (max-width: 700px) {
  .mbti-grid { grid-template-columns: repeat(2, 1fr); }
}

.mbti-card {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 12px; padding: 16px 14px;
  animation: fadein .25s ease;
  transition: border-color .2s;
  min-height: 160px;
  display: flex; flex-direction: column;
}
.mbti-card.analyst  { border-top: 3px solid var(--analyst); }
.mbti-card.diplomat { border-top: 3px solid var(--diplomat); }
.mbti-card.sentinel { border-top: 3px solid var(--sentinel); }
.mbti-card.explorer { border-top: 3px solid var(--explorer); }

.mbti-card-head { display: flex; align-items: baseline; gap: 7px; margin-bottom: 10px; }
.mbti-type {
  font-size: 1.1rem; font-weight: 800; letter-spacing: .05em;
}
.analyst  .mbti-type { color: var(--analyst); }
.diplomat .mbti-type { color: var(--diplomat); }
.sentinel .mbti-type { color: var(--sentinel); }
.explorer .mbti-type { color: var(--explorer); }

.mbti-name { font-size: .78rem; color: var(--muted); font-weight: 500; }

.mbti-body { font-size: .875rem; line-height: 1.7; flex: 1; }

.mbti-loading {
  color: var(--muted); font-size: .82rem;
  display: flex; align-items: center; gap: 6px;
}
.dot-spin {
  display: inline-flex; gap: 3px; align-items: center;
}
.dot-spin span {
  width: 4px; height: 4px; border-radius: 50%;
  background: var(--muted); animation: dotpulse 1.2s infinite;
}
.dot-spin span:nth-child(2) { animation-delay: .2s; }
.dot-spin span:nth-child(3) { animation-delay: .4s; }
@keyframes dotpulse {
  0%,80%,100% { opacity:.2; transform:scale(.8); }
  40% { opacity:1; transform:scale(1); }
}

/* ── group legend ── */
.mbti-legend {
  max-width: 960px; margin: 20px auto 12px; padding: 0 24px;
  display: flex; gap: 16px; flex-wrap: wrap;
}
.legend-item {
  display: flex; align-items: center; gap: 6px;
  font-size: .8rem; color: var(--muted);
}
.legend-dot {
  width: 8px; height: 8px; border-radius: 50%;
}

/* ── markdown heading in cards ── */
strong.md-h {
  display: block;
  margin-top: .6em;
  font-size: 1em;
  color: var(--text);
  letter-spacing: .01em;
}
strong.md-h:first-child { margin-top: 0; }

/* ── model selector ── */
.model-row {
  display: flex; gap: 10px; margin-top: 10px;
  align-items: center; flex-wrap: wrap;
}
.model-item {
  display: flex; align-items: center; gap: 5px;
  font-size: .82rem;
}
.model-item label { color: var(--muted); white-space: nowrap; }
.model-item select {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: 6px; color: var(--text); font-size: .82rem;
  padding: 4px 8px; outline: none; cursor: pointer;
  transition: border-color .2s;
}
.model-item select:focus { border-color: var(--left); }
.model-item select.sel-left  { border-left: 2px solid var(--left); }
.model-item select.sel-right { border-left: 2px solid var(--right); }
.model-item select.sel-peace { border-left: 2px solid var(--peace); }
.model-item select.sel-mbti  { border-left: 2px solid var(--analyst); }

/* ── timeline ── */
.timeline {
  max-width: 720px; margin: 6px auto 0; padding: 0 24px;
  display: flex; align-items: stretch; gap: 3px; min-height: 24px;
  overflow: hidden;
}
.tl-seg {
  border-radius: 4px; padding: 0 6px;
  display: flex; align-items: center; justify-content: center;
  font-size: .68rem; font-weight: 600; white-space: nowrap;
  overflow: hidden; min-width: 0; flex: 1;
}
.tl-seg.pending { flex: 0 0 24px; }
.tl-seg.left  { background: var(--left-dim);  border: 1px solid var(--left);  color: var(--left); }
.tl-seg.right { background: var(--right-dim); border: 1px solid var(--right); color: var(--right); }
.tl-seg.peace { background: var(--peace-dim); border: 1px solid var(--peace); color: var(--peace); }
.tl-seg.pending { animation: tl-pulse .9s ease-in-out infinite; }
@keyframes tl-pulse { 0%,100%{opacity:.4} 50%{opacity:1} }

/* ── msg meta & inspector ── */
.msg-meta {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  margin-top: 7px; font-size: .68rem; color: var(--muted); font-family: monospace;
}
.msg-id { opacity: .65; }
.inspect-btn {
  background: none; border: 1px solid var(--border); color: var(--muted);
  border-radius: 4px; padding: 1px 7px; font-size: .75rem; cursor: pointer;
  opacity: 0; transition: opacity .15s; margin-left: auto;
}
.msg-card:hover .inspect-btn { opacity: 1; }
.inspect-btn.open { opacity: 1; color: var(--left); border-color: var(--left); }
.inspect-drawer {
  display: none; margin-top: 10px;
  background: rgba(255,255,255,.025); border: 1px solid var(--border);
  border-radius: 8px; padding: 12px; font-size: .74rem;
  font-family: monospace; line-height: 1.65;
}
.inspect-drawer.open { display: block; }
.i-kv { display: flex; gap: 8px; margin-bottom: 4px; }
.i-kv .k { color: var(--muted); flex-shrink: 0; min-width: 80px; }
.i-kv .v { color: var(--text); word-break: break-all; }
.i-sep { border: none; border-top: 1px solid var(--border); margin: 8px 0; }
.i-msg { margin-bottom: 5px; padding: 5px 8px; border-radius: 4px; }
.i-msg.user      { border-left: 2px solid var(--muted);  background: rgba(255,255,255,.02); }
.i-msg.assistant { border-left: 2px solid var(--left);   background: rgba(88,166,255,.04); }
.i-role { font-size: .62rem; color: var(--muted); text-transform: uppercase; margin-bottom: 3px; }
.i-text { color: var(--text); white-space: pre-wrap; word-break: break-word; }

/* ── peace inspector ── */
.peace-meta {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  margin-top: 12px; font-size: .68rem; color: var(--muted); font-family: monospace;
}
.peace-inspect-btn {
  background: none; border: 1px solid var(--border); color: var(--muted);
  border-radius: 4px; padding: 1px 7px; font-size: .75rem; cursor: pointer;
  opacity: 0; transition: opacity .15s; margin-left: auto;
}
.peace-card:hover .peace-inspect-btn { opacity: 1; }
.peace-inspect-btn.open { opacity: 1; color: var(--peace); border-color: var(--peace); }

/* ── model badge ── */
.model-badge {
  font-size: .68rem; font-weight: 400;
  color: var(--muted); letter-spacing: .02em;
  margin-left: 5px; vertical-align: middle;
}

/* ── cursor ── */
.cursor {
  display: inline-block; width: 2px; height: 1em;
  background: var(--muted); vertical-align: text-bottom;
  animation: blink .65s step-end infinite;
}
@keyframes blink { 50% { opacity:0; } }
</style>
</head>
<body>

<header>
  <div class="brain-logo">
    <div class="brain-half l">L</div>
    <div class="brain-half r">R</div>
  </div>
  <h1><span class="l">左</span><span class="r">右</span>脑</h1>
  <p class="subtitle">逻辑 vs 直觉 &nbsp;·&nbsp; 理性 vs 感性 &nbsp;·&nbsp; 16种人格视角</p>
</header>

<!-- Tab bar -->
<div class="tab-bar">
  <button class="tab-btn active" id="tab-debate-btn" onclick="switchTab('debate')">⚡ 左右脑辩论</button>
  <button class="tab-btn"        id="tab-mbti-btn"  onclick="switchTab('mbti')">🎭 MBTI 全景</button>
</div>

<!-- ══ 辩论 panel ══════════════════════════════════════════════════════════ -->
<div id="panel-debate">
  <div class="form-wrap">
    <textarea id="d-q" rows="3" placeholder="输入一个问题、论题或两难困境……

例：人工智能会让人类变懒吗？
例：幸福更依赖物质还是精神？"></textarea>
    <div class="model-row">
      <div class="model-item">
        <label>🔵 左脑</label>
        <select id="d-left-model" class="sel-left">
          <option value="claude-haiku-4-5-20251001" selected>Haiku 4.5</option>
          <option value="claude-sonnet-4-6">Sonnet 4.6</option>
          <option value="claude-opus-4-6">Opus 4.6</option>
        </select>
      </div>
      <div class="model-item">
        <label>🟠 右脑</label>
        <select id="d-right-model" class="sel-right">
          <option value="claude-haiku-4-5-20251001">Haiku 4.5</option>
          <option value="claude-sonnet-4-6">Sonnet 4.6</option>
          <option value="claude-opus-4-6" selected>Opus 4.6</option>
        </select>
      </div>
      <div class="model-item">
        <label>🕊️ 和事佬</label>
        <select id="d-peace-model" class="sel-peace">
          <option value="claude-haiku-4-5-20251001">Haiku 4.5</option>
          <option value="claude-sonnet-4-6" selected>Sonnet 4.6</option>
          <option value="claude-opus-4-6">Opus 4.6</option>
        </select>
      </div>
    </div>
    <div class="form-row">
      <span class="rounds-label">辩论回合</span>
      <input type="number" id="d-rounds" value="3" min="1" max="8">
      <button class="btn-start" id="d-btn" onclick="startDebate()">开始辩论 ⚡</button>
    </div>
  </div>

  <div id="d-status" class="status-bar"></div>
  <div class="timeline" id="d-timeline"></div>

  <div class="arena" id="d-arena"></div>

  <div id="d-peace-wrap" class="peace-wrap" style="display:none">
    <div class="peace-card">
      <div class="peace-header">
        <div class="avatar peace">🕊️</div>
        <div>
          <div class="peace-title">和事佬<span class="model-badge" id="d-peace-model-badge"></span></div>
          <div class="peace-sub">综合双方，寻找更高的智慧</div>
        </div>
      </div>
      <div class="peace-text" id="d-peace-text"></div>
      <div class="peace-meta" id="d-peace-meta"></div>
      <div class="inspect-drawer" id="d-peace-drawer"></div>
    </div>
  </div>
</div>

<!-- ══ MBTI panel ═══════════════════════════════════════════════════════════ -->
<div id="panel-mbti" style="display:none">
  <div class="form-wrap">
    <textarea id="m-q" rows="2" placeholder="输入一个问题，看看 16 种 MBTI 人格怎么回答……

例：你害怕死亡吗？
例：钱和自由，你选哪个？"></textarea>
    <div class="form-row">
      <div class="model-item">
        <label>🎭 模型</label>
        <select id="m-model" class="sel-mbti">
          <option value="claude-haiku-4-5-20251001" selected>Haiku 4.5</option>
          <option value="claude-sonnet-4-6">Sonnet 4.6</option>
          <option value="claude-opus-4-6">Opus 4.6</option>
        </select>
      </div>
      <button class="btn-start" id="m-btn" onclick="startMbti()" style="margin-left:auto">全员回答 🎭</button>
    </div>
  </div>

  <div id="m-status" class="status-bar"></div>

  <div class="mbti-legend">
    <div class="legend-item"><div class="legend-dot" style="background:var(--analyst)"></div>分析家（NT）</div>
    <div class="legend-item"><div class="legend-dot" style="background:var(--diplomat)"></div>外交家（NF）</div>
    <div class="legend-item"><div class="legend-dot" style="background:var(--sentinel)"></div>守护者（SJ）</div>
    <div class="legend-item"><div class="legend-dot" style="background:var(--explorer)"></div>探险家（SP）</div>
  </div>

  <div class="mbti-grid" id="m-grid"></div>
</div>

<script>
// ── 工具 ──────────────────────────────────────────────────────────────────────
function renderMd(text) {
  return text
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    // heading：# / ## / ### → 加粗放大，独立一行
    .replace(/^#{1,6} (.+)$/gm, '<strong class="md-h">$1</strong>')
    // bold / italic
    .replace(/\*\*(.+?)\*\*/gs,'<strong>$1</strong>')
    .replace(/\*(.+?)\*/gs,'<em>$1</em>');
}

function setStatus(id, msg, cls='') {
  const el = document.getElementById(id);
  el.textContent = msg; el.className = 'status-bar ' + cls;
}

// ── Tab ───────────────────────────────────────────────────────────────────────
function switchTab(tab) {
  document.getElementById('panel-debate').style.display = tab==='debate' ? '' : 'none';
  document.getElementById('panel-mbti').style.display  = tab==='mbti'   ? '' : 'none';
  document.getElementById('tab-debate-btn').classList.toggle('active', tab==='debate');
  document.getElementById('tab-mbti-btn').classList.toggle('active',   tab==='mbti');
}

// ── 辩论 ──────────────────────────────────────────────────────────────────────
let dCurText=null, dCurCursor=null, dPeaceCursor=null, dLastRound=0;
let dCurCard=null, dCurTlSeg=null, dTlStart=0;

function toggleInspect(btn) {
  const drawer = btn.closest('.msg-card')
    ? btn.closest('.msg-card').querySelector('.inspect-drawer')
    : document.getElementById('d-peace-drawer');
  const open = drawer.classList.toggle('open');
  btn.classList.toggle('open', open);
  btn.textContent = open ? '✕' : '⋯';
}

function startDebate() {
  const q = document.getElementById('d-q').value.trim();
  const rounds = parseInt(document.getElementById('d-rounds').value)||3;
  if (!q) { document.getElementById('d-q').focus(); setStatus('d-status','⚠️ 请输入一个问题','error'); return; }

  document.getElementById('d-arena').innerHTML='';
  document.getElementById('d-timeline').innerHTML='';
  document.getElementById('d-peace-wrap').style.display='none';
  document.getElementById('d-peace-text').textContent='';
  document.getElementById('d-peace-meta').innerHTML='';
  document.getElementById('d-peace-drawer').innerHTML='';
  document.getElementById('d-peace-drawer').classList.remove('open');
  dCurText=null; dCurCursor=null; dPeaceCursor=null; dLastRound=0;
  dCurCard=null; dCurTlSeg=null; dTlStart=0;
  document.getElementById('d-btn').disabled=true;
  setStatus('d-status','⚡ 正在准备辩论……','active');

  fetch('/debate',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({question:q,rounds,
      left_model:  document.getElementById('d-left-model').value,
      right_model: document.getElementById('d-right-model').value,
      peace_model: document.getElementById('d-peace-model').value,
    })})
  .then(r=>{
    const reader=r.body.getReader(), dec=new TextDecoder(); let buf='';
    function pump(){ reader.read().then(({done,value})=>{
      if(done)return; buf+=dec.decode(value,{stream:true});
      const parts=buf.split('\n\n'); buf=parts.pop();
      parts.forEach(p=>{ if(p.startsWith('data: ')) try{debateEvent(JSON.parse(p.slice(6)))}catch(_){} });
      pump();
    }); }
    pump();
  }).catch(e=>{ setStatus('d-status','❌ '+e.message,'error'); document.getElementById('d-btn').disabled=false; });
}

const D_ROLES={left:{label:'左脑',emoji:'🔵',cls:'left'},right:{label:'右脑',emoji:'🟠',cls:'right'}};

const MODEL_SHORTNAMES = {
  'claude-haiku-4-5-20251001': 'Haiku 4.5',
  'claude-sonnet-4-6': 'Sonnet 4.6',
  'claude-opus-4-6': 'Opus 4.6',
};
function shortModel(m) { return MODEL_SHORTNAMES[m] || m; }

function buildInspectHTML(ev) {
  const rows = [
    ['message id', `<span class="msg-id">${ev.msg_id||'—'}</span>`],
    ['input tokens', ev.in_tok],
    ['output tokens', ev.out_tok],
    ['duration', `${(ev.dur/1000).toFixed(2)}s`],
    ['context turns', Math.floor((ev.ctx||[]).filter(m=>m.role==='assistant').length)],
  ].map(([k,v])=>`<div class="i-kv"><span class="k">${k}</span><span class="v">${v}</span></div>`).join('');
  const msgs = (ev.ctx||[]).map(m=>`
    <div class="i-msg ${m.role}">
      <div class="i-role">${m.role}</div>
      <div class="i-text">${m.text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}</div>
    </div>`).join('');
  return `${rows}<hr class="i-sep">${msgs}`;
}

function debateEvent(ev) {
  const arena=document.getElementById('d-arena');
  if(ev.e==='start'){
    // ── 时间轴段（D）──
    const seg=document.createElement('div');
    seg.className=`tl-seg ${ev.role==='peace'?'peace':ev.role} pending`;
    seg.textContent = ev.role==='left'?'L':ev.role==='right'?'R':'🕊️';
    document.getElementById('d-timeline').appendChild(seg);
    dCurTlSeg=seg; dTlStart=Date.now();

    if(ev.role!=='peace'){
      if(ev.round!==dLastRound){
        dLastRound=ev.round;
        const d=document.createElement('div'); d.className='round-divider';
        d.textContent=`第 ${ev.round} 回合`; arena.appendChild(d);
      }
      const r=D_ROLES[ev.role];
      const card=document.createElement('div'); card.className='msg-card';
      card.innerHTML=`<div class="avatar ${r.cls}">${r.emoji}</div>
        <div class="msg-body">
          <div class="msg-name ${r.cls}">${r.label}<span class="model-badge">${shortModel(ev.model)}</span></div>
          <div class="msg-text"></div>
          <div class="msg-meta" style="display:none"></div>
          <div class="inspect-drawer"></div>
        </div>
        <button class="inspect-btn" onclick="toggleInspect(this)" title="查看调用详情">⋯</button>`;
      arena.appendChild(card);
      dCurCard=card;
      dCurText=card.querySelector('.msg-text');
      dCurCursor=document.createElement('span'); dCurCursor.className='cursor';
      dCurText.appendChild(dCurCursor);
      setStatus('d-status',`💭 第 ${ev.round} 回合 · ${r.label} 发言中……`,'active');
    } else {
      document.getElementById('d-peace-wrap').style.display='';
      document.getElementById('d-peace-model-badge').textContent = shortModel(ev.model);
      const pt=document.getElementById('d-peace-text');
      dPeaceCursor=document.createElement('span'); dPeaceCursor.className='cursor';
      pt.appendChild(dPeaceCursor);
      setStatus('d-status','🕊️ 和事佬正在综合……','active');
    }

  } else if(ev.e==='chunk'){
    if(ev.role==='peace'){
      const pt=document.getElementById('d-peace-text');
      pt.insertBefore(document.createTextNode(ev.t),dPeaceCursor);
    } else if(dCurText){
      dCurText.insertBefore(document.createTextNode(ev.t),dCurCursor);
    }

  } else if(ev.e==='end'){
    // ── 时间轴完成（D）──
    const dur = Date.now() - dTlStart;
    if(dCurTlSeg){
      dCurTlSeg.classList.remove('pending');
      dCurTlSeg.style.flex = Math.max(dur / 100, 1).toFixed(1);
      const lbl = ev.role==='left'?'左脑':'右脑';
      dCurTlSeg.textContent = `${lbl} ${(dur/1000).toFixed(1)}s`;
      dCurTlSeg=null;
    }
    // ── 渲染正文 ──
    if(dCurCursor){dCurCursor.remove();dCurCursor=null;}
    if(dCurText){dCurText.innerHTML=renderMd(dCurText.textContent);dCurText=null;}
    // ── Meta（A）──
    if(dCurCard){
      const meta=dCurCard.querySelector('.msg-meta');
      meta.style.display='';
      meta.innerHTML=`<span class="msg-id">${ev.msg_id||''}</span><span>·</span>`+
        `<span>${ev.in_tok} in · ${ev.out_tok} out</span><span>·</span>`+
        `<span>${(ev.dur/1000).toFixed(2)}s</span>`;
      // ── Inspector（C）──
      dCurCard.querySelector('.inspect-drawer').innerHTML = buildInspectHTML(ev);
      dCurCard=null;
    }

  } else if(ev.e==='done'){
    // ── 时间轴完成和事佬（D）──
    const dur = Date.now() - dTlStart;
    if(dCurTlSeg){
      dCurTlSeg.classList.remove('pending');
      dCurTlSeg.style.flex = Math.max(dur / 100, 1).toFixed(1);
      dCurTlSeg.textContent = `和事佬 ${(dur/1000).toFixed(1)}s`;
      dCurTlSeg=null;
    }
    if(dPeaceCursor){dPeaceCursor.remove();dPeaceCursor=null;}
    const pt=document.getElementById('d-peace-text');
    pt.innerHTML=renderMd(pt.textContent);
    // ── 和事佬 Meta（A）+ Inspector（C）──
    const pm = document.getElementById('d-peace-meta');
    pm.innerHTML=`<span class="msg-id">${ev.msg_id||''}</span><span>·</span>`+
      `<span>${ev.in_tok} in · ${ev.out_tok} out</span><span>·</span>`+
      `<span>${(ev.dur/1000).toFixed(2)}s</span>`+
      `<button class="peace-inspect-btn" onclick="togglePeaceInspect(this)" title="查看调用详情">⋯</button>`;
    setStatus('d-status','✅ 辩论结束','done');
    document.getElementById('d-btn').disabled=false;
    document.getElementById('d-btn').textContent='再辩一轮 ⚡';

  } else if(ev.e==='error'){
    if(dCurCursor)dCurCursor.remove(); if(dPeaceCursor)dPeaceCursor.remove();
    if(dCurTlSeg){dCurTlSeg.classList.remove('pending');dCurTlSeg=null;}
    setStatus('d-status','❌ '+ev.msg,'error');
    document.getElementById('d-btn').disabled=false;
  }
}

function togglePeaceInspect(btn) {
  const drawer = document.getElementById('d-peace-drawer');
  const open = drawer.classList.toggle('open');
  btn.classList.toggle('open', open);
  btn.textContent = open ? '✕' : '⋯';
}

document.getElementById('d-q').addEventListener('keydown',e=>{
  if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();startDebate();}
});

// ── MBTI ──────────────────────────────────────────────────────────────────────
const MBTI_META = {
  INTJ:['战略家','analyst'],  INTP:['逻辑学家','analyst'],
  ENTJ:['指挥官','analyst'],  ENTP:['辩论家','analyst'],
  INFJ:['提倡者','diplomat'], INFP:['调停者','diplomat'],
  ENFJ:['主人公','diplomat'], ENFP:['竞选者','diplomat'],
  ISTJ:['物流师','sentinel'], ISFJ:['守卫者','sentinel'],
  ESTJ:['总经理','sentinel'], ESFJ:['执政官','sentinel'],
  ISTP:['鉴赏家','explorer'], ISFP:['探险家','explorer'],
  ESTP:['企业家','explorer'], ESFP:['表演者','explorer'],
};

function buildMbtiGrid() {
  const grid = document.getElementById('m-grid');
  grid.innerHTML = '';
  // 按 analyst/diplomat/sentinel/explorer 顺序，每组4个
  const order = ['INTJ','INTP','ENTJ','ENTP','INFJ','INFP','ENFJ','ENFP',
                  'ISTJ','ISFJ','ESTJ','ESFJ','ISTP','ISFP','ESTP','ESFP'];
  order.forEach(type => {
    const [name, group] = MBTI_META[type];
    const card = document.createElement('div');
    card.className = `mbti-card ${group}`;
    card.id = `mbti-${type}`;
    card.innerHTML = `
      <div class="mbti-card-head">
        <span class="mbti-type">${type}</span>
        <span class="mbti-name">${name}</span>
      </div>
      <div class="mbti-body">
        <div class="mbti-loading">
          <div class="dot-spin"><span></span><span></span><span></span></div>
          思考中
        </div>
      </div>`;
    grid.appendChild(card);
  });
}

function typewrite(el, text, speed=12) {
  el.innerHTML = '';
  let i = 0;
  const id = setInterval(() => {
    if (i < text.length) { el.textContent += text[i++]; }
    else { clearInterval(id); el.innerHTML = renderMd(el.textContent); }
  }, speed);
}

function startMbti() {
  const q = document.getElementById('m-q').value.trim();
  if (!q) { document.getElementById('m-q').focus(); setStatus('m-status','⚠️ 请输入一个问题','error'); return; }

  buildMbtiGrid();
  document.getElementById('m-btn').disabled = true;
  let done = 0;
  setStatus('m-status', '⚡ 16 个人格同时思考中……', 'active');

  fetch('/mbti', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({question: q, mbti_model: document.getElementById('m-model').value})})
  .then(r => {
    const reader = r.body.getReader(), dec = new TextDecoder(); let buf = '';
    function pump() { reader.read().then(({done: d, value}) => {
      if (d) return;
      buf += dec.decode(value, {stream:true});
      const parts = buf.split('\n\n'); buf = parts.pop();
      parts.forEach(p => {
        if (!p.startsWith('data: ')) return;
        try {
          const ev = JSON.parse(p.slice(6));
          if (ev.e === 'result') {
            done++;
            const card = document.getElementById(`mbti-${ev.mbti}`);
            if (card) {
              const body = card.querySelector('.mbti-body');
              typewrite(body, ev.content);
            }
            setStatus('m-status', `⚡ ${done}/16 已回答……`, 'active');
          } else if (ev.e === 'error') {
            const card = document.getElementById(`mbti-${ev.mbti}`);
            if (card) card.querySelector('.mbti-body').innerHTML = `<span style="color:#f85149;font-size:.82rem">出错了</span>`;
          } else if (ev.e === 'all_done') {
            setStatus('m-status', '✅ 全部 16 种人格已回答', 'done');
            document.getElementById('m-btn').disabled = false;
            document.getElementById('m-btn').textContent = '再问一次 🎭';
          }
        } catch(_) {}
      });
      pump();
    }); }
    pump();
  }).catch(e => {
    setStatus('m-status', '❌ ' + e.message, 'error');
    document.getElementById('m-btn').disabled = false;
  });
}

document.getElementById('m-q').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); startMbti(); }
});
</script>
</body>
</html>
"""

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5002))
    print(f"\n🧠 左右脑 · http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
