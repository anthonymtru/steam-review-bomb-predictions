"""The full run's four readers: three reviewers who each see a different part of the page, and a memory check
that sees only the name."""
from pages import HERE, anonymiser, render

READERS = ["casual", "mid", "extensive", "name_only"]
FIRST_LINES = 300
CASUAL = ("Price:", "Genres:")
MID = CASUAL + ("Released:", "DLC listed:", "Features:")


def instructions(reader, start, end):
    name = reader == "name_only"
    text = (HERE / "personas/full_run.md").read_text(encoding="utf-8").format(
        start=start, end=end,
        intro="You are given only the name of a Steam game, no page." if name else
              "You are reading part of a Steam store page with the game's name hidden.",
        rule="Use whatever you know about the game." if name else
             "Judge from the page, in character. Don't try to work out which game it is before giving your number.",
        guess='always ""' if name else 'the title, only if you think you recognise the game, otherwise ""')
    return text if name else (HERE / f"personas/{reader}.md").read_text(encoding="utf-8") + "\n" + text


def viewer(raw, df):
    hide, seen = anonymiser(raw), {}

    def anon(a, limit):
        if a not in seen:
            seen[a] = hide(a, 10**9)                            # slow, so once per game
        t = seen[a]
        return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + " ..."

    def view(a, reader):
        if reader == "name_only":
            return f"Name: {df.name[a]}"
        limit = 1500 if reader == "extensive" else FIRST_LINES
        page = render(a, raw[a], df.loc[a], lambda x: anon(x, limit)).replace("not sold separately today", "not shown")
        if reader == "extensive":
            return page
        facts, words = page.split("\nDescription:\n", 1)
        keep = [x for x in facts.split("\n") if x.startswith(CASUAL if reader == "casual" else MID)]
        return "\n".join(keep + ["First lines of the description:", words])
    return view
