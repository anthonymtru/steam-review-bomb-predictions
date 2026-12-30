"""Look back: ask an older AI model, whose training data ends in July 2025, which games get bombed after that.

  python src/07_look_back.py          shows the number of calls and the cost, sends nothing
  python src/07_look_back.py --send   asks before spending, then sends, waits and saves the answers

Safe to stop and run again: it picks up the batch it already paid for. Needs an Anthropic API key or an
`ant auth login` sign-in. If it finds neither it asks for a key, hidden while typed, used once and never saved."""
import argparse, getpass, hashlib, json, os, time
import anthropic
import numpy as np
import pandas as pd
from pages import DATA, table
from views import READERS, instructions, viewer

MODEL = "claude-haiku-4-5-20251001"
PRICE_IN, PRICE_OUT = 1.00 / 2, 5.00 / 2          # dollars per million tokens, batch price
MAX_COST, REPEATS, SEED = 6.00, 150, 20261230
CUT = pd.Timestamp("2025-08-01")
ANSWERS, STATE = DATA / "look_back_answers.csv", DATA / "raw" / "look_back_batch.json"
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["reason", "chance", "guess"],
          "properties": {"reason": {"type": "string"}, "chance": {"type": "number"}, "guess": {"type": "string"}}}


def build():
    """Every reader sees every game once. The reviewers see 150 random games a second time, only to
    check whether they agree with themselves; those second answers are never scored."""
    df, raw = table()
    df = df[df.released <= CUT - pd.DateOffset(months=3)]
    view = viewer(raw, df)
    again = np.random.default_rng(SEED).choice(df.index, REPEATS, replace=False)
    out = {}
    for r in READERS:
        system = instructions(r, "August 2025", "December 2026")
        for ask, games in [(1, df.index), (2, [] if r == "name_only" else again)]:
            for a in games:
                out[f"{r}-{a}-{ask}"] = dict(
                    model=MODEL, max_tokens=400, system=system, messages=[{"role": "user", "content": view(a, r)}],
                    output_config={"format": {"type": "json_schema", "schema": SCHEMA}})
    return out


def cost(reqs):
    tokens_in = sum((len(p["system"]) + len(p["messages"][0]["content"])) / 3.5 + 250 for p in reqs.values())
    return tokens_in, (tokens_in * PRICE_IN + len(reqs) * 90 * PRICE_OUT) / 1e6


def connect():
    url = os.environ.get("PREDICT_TEST_URL", "https://api.anthropic.com")
    try:
        client = anthropic.Anthropic(base_url=url)
        client.models.retrieve(MODEL)                                  # free: checks the sign-in and the model
        return client
    except (anthropic.AuthenticationError, anthropic.AnthropicError, TypeError) as e:
        if isinstance(e, anthropic.APIError) and not isinstance(e, anthropic.AuthenticationError):
            raise
    client = anthropic.Anthropic(base_url=url, api_key=getpass.getpass("Paste your Anthropic API key (hidden): ").strip())
    client.models.retrieve(MODEL)
    return client


def read(message):
    if message.stop_reason != "end_turn":
        return None
    d = json.loads(next(b.text for b in message.content if b.type == "text"))
    return d if 0 <= d["chance"] <= 100 else None


def save(done):
    rows = [dict(zip(["reader", "appid", "ask"], k.split("-")), **v) for k, v in done.items()]
    pd.DataFrame(rows)[["reader", "appid", "ask", "chance", "guess", "reason"]].to_csv(ANSWERS, index=False)


def load_done():
    if not ANSWERS.exists():
        return {}
    d = pd.read_csv(ANSWERS, keep_default_na=False)
    return {f"{r.reader}-{r.appid}-{r.ask}": dict(chance=r.chance, guess=r.guess, reason=r.reason) for r in d.itertuples()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true")
    send = ap.parse_args().send
    reqs, done = build(), load_done()
    mark = hashlib.sha256(json.dumps(reqs, sort_keys=True).encode()).hexdigest()
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if state and state["questions"] != mark:
        raise SystemExit("The questions have changed since the last batch. Move the old answers and "
                         f"{STATE.name} away first, so two versions never mix.")
    todo = {k: v for k, v in reqs.items() if k not in done}
    tokens, dollars = cost(todo)
    print(f"{len(reqs):,} questions, {len(done):,} answered. Left: {len(todo):,} calls to {MODEL}, "
          f"about {tokens / 1e6:.1f}M tokens in, roughly ${dollars:.2f}.")
    if not send or not todo:
        return
    if dollars > MAX_COST:
        raise SystemExit(f"That is over the ${MAX_COST:.0f} limit set in this file. Nothing sent.")
    client = connect()
    if not state.get("batch"):
        if input("Send them? This spends money. Type yes: ").strip().lower() != "yes":
            raise SystemExit("Nothing sent.")
        first = next(iter(todo))
        got = read(client.messages.create(**todo[first]))               # one live call, so a mistake costs a cent
        if got is None:
            raise SystemExit("The test call gave no usable answer. Batch not sent.")
        print("Test call worked:", got)
        batch = client.messages.batches.create(requests=[dict(custom_id=k, params=v) for k, v in todo.items()])
        state = dict(batch=batch.id, questions=mark)
        STATE.write_text(json.dumps(state))
        print("Sent. You can close this and run the same command later to collect the answers.")
    while (batch := client.messages.batches.retrieve(state["batch"])).processing_status != "ended":
        print(f"  waiting: {batch.request_counts.processing:,} still to go", flush=True)
        time.sleep(float(os.environ.get("PREDICT_TEST_WAIT", 60)))
    used_in = used_out = 0
    for r in client.messages.batches.results(state["batch"]):
        if r.result.type != "succeeded":
            continue
        used_in, used_out = used_in + r.result.message.usage.input_tokens, used_out + r.result.message.usage.output_tokens
        if (got := read(r.result.message)) is not None:
            done[r.custom_id] = got
    save(done)
    STATE.write_text(json.dumps(dict(questions=mark)))                  # collected: a re-run may send what's missing
    print(f"Saved {len(done):,} of {len(reqs):,} answers. Cost about ${(used_in * PRICE_IN + used_out * PRICE_OUT) / 1e6:.2f}.")
    if len(done) < len(reqs):
        print("Run the same command again to ask only for the missing ones.")


if __name__ == "__main__":
    main()
