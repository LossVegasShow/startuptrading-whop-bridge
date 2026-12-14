

from pipeline import votes
from pipeline.votes import Comment

PICK = {"type": "pick", "question": "Who gets the last bed: Tank or Cheeto?", "options": ["tank", "cheeto"]}


def c(author, text, platform="youtube", published="", likes=0, order=0):
    return Comment(platform=platform, author=author, text=text, published=published, likes=likes, order=order)


def test_names_aliases_and_emoji():
    opts = votes.options_for(PICK)
    assert votes.classify("TANK!!! he deserves it", opts) == "tank"
    assert votes.classify("cheetos all the way", opts) == "cheeto"
    assert votes.classify("🍊🍊🍊", opts) == "cheeto"
    assert votes.classify("🧱", opts) == "tank"


def test_both_or_neither_is_no_vote():
    opts = votes.options_for(PICK)
    assert votes.classify("tank or cheeto, I love both", opts) is None
    assert votes.classify("first!", opts) is None


def test_word_boundaries():
    opts = votes.options_for(PICK)
    assert votes.classify("thanks for the episode", opts) is None   # 'thanks' is not 'tank'
    assert votes.classify("tankless", opts) is None


def test_mentions_are_ignored():
    opts = votes.options_for(PICK)
    assert votes.classify("@tankfan99 cheeto obviously", opts) == "cheeto"


def test_emoji_without_variation_selector():
    vote = {"type": "pick", "options": ["pepper", "hazel"]}
    opts = votes.options_for(vote)
    assert votes.classify("🌶", opts) == "pepper"
    assert votes.classify("🌶️", opts) == "pepper"


def test_one_vote_per_account_first_counts():
    res = votes.tally([c("maria", "tank", order=1), c("maria", "cheeto", order=2), c("bob", "cheeto", order=3)], PICK)
    assert res.counts == {"tank": 1, "cheeto": 1}
    assert res.rejected["repeat_account"] == 1


def test_platforms_add_up_and_same_handle_on_two_platforms_counts_twice():
    res = votes.tally([c("maria", "tank", "youtube"), c("maria", "tank", "tiktok"), c("x", "cheeto", "instagram")], PICK)
    assert res.counts == {"tank": 2, "cheeto": 1}
    assert res.winner == "tank"
    assert res.by_platform["tiktok"]["tank"] == 1


def test_tie_goes_to_first_to_reach_it():
    cs = [c("a", "cheeto", order=1), c("b", "tank", order=2), c("d", "tank", order=3), c("e", "cheeto", order=4)]
    res = votes.tally(cs, PICK)
    assert res.counts == {"tank": 2, "cheeto": 2}
    assert res.winner == "tank" and res.tie_broken


def test_after_close_is_rejected():
    cs = [c("a", "tank", published="2026-12-16T14:00:00Z"), c("b", "cheeto", published="2026-12-16T16:00:00Z")]
    res = votes.tally(cs, PICK, closes_at="2026-12-16T15:00:00Z")
    assert res.counts == {"tank": 1, "cheeto": 0}
    assert res.rejected["after_close"] == 1


def test_story_vote_yes_no():
    vote = {"type": "story", "question": "Should Biscuit tell Duchess?"}
    res = votes.tally([c("a", "YES tell her"), c("b", "nah"), c("d", "yes yes")], vote)
    assert res.counts == {"yes": 2, "no": 1}


def test_thanks_prefers_most_liked():
    cs = [c("early", "tank", order=1), c("liked", "tank", likes=40, order=2), c("z", "cheeto", order=3)]
    res = votes.tally(cs, PICK, thank_n=1)
    assert res.thank["tank"] == ["@liked"]
    assert votes.thanks_line(res) == "Tank won thanks to @liked"


def test_parse_pasted():
    text = "@maria: TANK\nbob | cheeto 🍊\njust a line without handle\n"
    cs = votes.parse_pasted(text, "tiktok")
    assert [(x.author, x.text) for x in cs] == [("maria", "TANK"), ("bob", "cheeto 🍊")]


def test_utc_iso_new_york():
    assert votes.utc_iso("2026-12-16", "10:00", "America/New_York") == "2026-12-16T15:00:00Z"


def test_result_caption():
    res = votes.tally([c("a", "tank"), c("b", "tank"), c("d", "cheeto")], PICK)
    assert votes.result_caption(res) == "Tank 67%  /  Cheeto 33%"
