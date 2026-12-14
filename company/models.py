"""Structured outputs for the wave 1 agents."""
from typing import List, Literal

from pydantic import BaseModel, Field


class Segment(BaseModel):
    minute: int = Field(description='Planned start, in minutes from the top of the stream.')
    title: str
    what_jack_shows: str


class StreamPackage(BaseModel):
    market: str = Field(description='The market this stream will most likely focus on (ES, NQ, RTY, GC, CL, or "ES and NQ"). '
                                    'Jack decides on the morning; this is the best guess for the packaging.')
    headline: str = Field(description='The title before the date suffix, 45 characters or fewer. Lead with the market and '
                                      'the level or idea, promise a takeaway (plan, stop, size), use risk/stop/size/ticks '
                                      'words. Not a diary note. Never a dollar figure. Example: "NQ 25,300: the level '
                                      'that decides this week".')
    takeaway: str = Field(description='First description line: what the viewer gets from this stream, one sentence.')
    cold_open: str = Field(description='The line Jack opens with: "Today\'s moving market is ..." plus why, one sentence.')
    plan_focus: str = Field(description='What the plan segment teaches: the one level, how the stop is set in ticks, '
                                        'how size follows.')
    level: str = Field(description='The price level the plan is built around (for example "25,300"), or a two-word idea '
                                   'if there is no level yet. Goes on the live thumbnail. Never a dollar figure.')
    thumbnail_words: str = Field(description='At most 3 words for the thumbnail: the market and one number. Never a dollar '
                                             'figure.')
    lesson: str = Field(description='The one thing this stream teaches.')
    free_tool: Literal['position-size calculator', 'prop-firm planner', 'ATR Expansion Bar indicator',
                       'TradingView ATR planner']
    discord_note: str = Field(description='Two lines for Discord announcing the stream and its lesson.')
    x_post: str = Field(description='Under 180 characters announcing the stream (the risk line is added after). '
                                    'No links.')


class Chapter(BaseModel):
    timestamp: str = Field(description='h:mm:ss or m:ss, taken from the transcript.')
    label: str


class ReplayPackage(BaseModel):
    market: str = Field(description='The market the stream mostly traded, from the transcript.')
    headline: str = Field(description='Replay title before the date suffix, 45 characters or fewer: market + level or idea '
                                      '+ takeaway, built around the clearest lesson. Never a dollar figure.')
    takeaway: str = Field(description='First description line: what the viewer gets from the replay, one sentence.')
    chapters: List[Chapter]
    description: str
    best_moment: str = Field(description='The single strongest teaching moment, with its timestamp.')


class MarketRead(BaseModel):
    market: str
    direction: Literal['up', 'down', 'sideways', 'unclear']
    strength: str = Field(description='As shown on the screenshot, e.g. a score or "strong". Never invent a number.')


class MorningScan(BaseModel):
    readable: bool = Field(description='False if the screenshot is not a Market Selector scan or is unreadable.')
    markets: List[MarketRead]
    lead_market: str = Field('', description='The market with the clearest trend on the screenshot, as its symbol (ES, NQ, GC, '
                                         'CL...). Empty if unreadable.')
    key_level: str = Field('', description='A price level shown on the screenshot for the lead market, if one is shown. Empty '
                                       'otherwise. Never invent one.')
    x_post: str = Field(description='Under 180 characters (the risk line is added after): which markets lead the trend '
                                    'read this morning. No links, no calls, '
                                    'no entries, no targets.')
    card_text: str = Field(description='Short text for the Morning Scan card: up to 5 lines.')


class CommentReply(BaseModel):
    comment_id: str
    reply: str = Field(description='Reply in Jack\'s voice, one to three sentences. Empty string to skip this comment.')
    skip_reason: str = Field(description='Why it was skipped (spam, abuse, distress, asks for a trade call), or empty.')
    question_for_lesson: str = Field(description='If the comment asks a good teaching question, restate it. Else empty.')
    hold: bool = Field(False, description='True only for spam, scams, impersonation of Jack, or links to paid signals. '
                                          'It goes to Held for review after a person approves.')


class CommentReplies(BaseModel):
    replies: List[CommentReply]


class CommunityPost(BaseModel):
    text: str = Field(description='The post text. For a poll, the question only.')
    kind: Literal['sunday poll', 'monday chart', 'size it or skip it', 'stopped-out']
    poll_options: List[str] = Field(default_factory=list, description='2 to 4 options, polls only. Empty otherwise.')
    visual: str = Field('', description='What image goes with it (a chart Jack marks up, a Risk Card). Empty if none.')


class CommunityPosts(BaseModel):
    posts: List[CommunityPost]


class AnswerPage(BaseModel):
    keyword: str
    title: str = Field(description='Page title answering the search directly.')
    slug: str
    meta_description: str = Field(description='Under 155 characters.')
    body_markdown: str = Field(description='600 to 1,000 words. Answers the question in the first paragraph, includes one '
                                           'worked example with real contract specs, then points to the free tool.')
    worked_example: str = Field(description='The worked example on its own, one paragraph.')
    free_tool: str


class SearchNight(BaseModel):
    pages: List[AnswerPage]
    youtube_title: str
    youtube_script: str = Field(description='A 4 to 6 minute Lesson script answering one of tonight\'s searches.')


class PublicQuestion(BaseModel):
    url: str = Field(description='Where the question was asked. Must be a real page found by search.')
    platform: str
    question: str
    distress: bool = Field(description='True if the person describes large losses, debt or distress.')
    reply: str = Field(description='Helpful reply in Jack\'s voice that answers the question on its own.')
    tool_link: str = Field(description='A free tool link only if it directly answers the question, and never when '
                                       'distress is true. Else empty.')


class ListeningSweep(BaseModel):
    questions: List[PublicQuestion]
    pain_points: List[str] = Field(description='The recurring problems behind today\'s questions, most common first.')


class Brief(BaseModel):
    headline: str = Field(description='The one thing the operator should know this morning.')
    today: List[str] = Field(description='What happens today and who does it, in order.')
    needs_a_person: List[str]
    numbers: List[str] = Field(description='Numbers worth knowing, only from the data given. Never estimate.')
    recommendation: str


# ---- Wave 2 ------------------------------------------------------------------------------
class DMFlow(BaseModel):
    keyword: str
    opener: str = Field(description='First DM after someone comments the keyword: thanks, what they get, the link line.')
    follow_up: str = Field(description='Sent a day later if they opened the link: one tip and one question.')


class DMFlows(BaseModel):
    flows: List[DMFlow]


class Newsletter(BaseModel):
    subject: str = Field(description='Under 50 characters.')
    preheader: str = Field(description='Under 90 characters.')
    body: str = Field(description='"The Process": one market note, one lesson, one clip, the membership link at the end.')


class FaqEntry(BaseModel):
    id: str
    q: str
    a: str = Field(description='The answer, using only facts from the brand brief and the existing FAQ.')
    keywords: List[str]
    examples: List[str] = Field(default_factory=list, description='Other ways members phrase this question.')
    topic: str = Field(default='', description='Short topic label shared with related entries, e.g. "activation".')


class FaqUpdates(BaseModel):
    entries: List[FaqEntry]
    why: str


class Email(BaseModel):
    step: Literal['video', 'invite', 'trial_note']
    subject: str
    body: str


class OnboardingEmails(BaseModel):
    emails: List[Email]


class SupportAnswer(BaseModel):
    ticket_id: int
    answer: str = Field(description='Answer from the FAQ and setup docs only. If the docs do not cover it, say a person '
                                    'will follow up.')
    confident: bool = Field(description='False if the docs do not clearly answer it.')


class SupportAnswers(BaseModel):
    answers: List[SupportAnswer]


class ResearchedAnswer(BaseModel):
    ticket_id: int
    answer: str = Field(description='A short, plain answer from what the search found, in Jack\'s team\'s voice. Dates '
                                    'and figures exactly as the sources state them. If the sources do not settle it, say '
                                    'what is known and what is not. Empty when the question is about the member\'s own '
                                    'account, license, install or billing.')
    sources: List[str] = Field(description='The URLs the answer rests on, official ones first (cmegroup.com, '
                                           'ninjatrader.com, the prop firm\'s own site).')
    account_specific: bool = Field(description='True when only a person looking at the member\'s account can answer.')


class ResearchedAnswers(BaseModel):
    answers: List[ResearchedAnswer]


class WebResult(BaseModel):
    url: str
    title: str
    kind: Literal['own', 'reseller', 'piracy', 'complaint', 'review', 'press', 'other']
    note: str


class ReputationReport(BaseModel):
    results: List[WebResult]
    takedowns: List[str] = Field(description='One drafted takedown or correction request per reseller or piracy page, '
                                             'starting with its URL.')


class ToolSpec(BaseModel):
    name: str
    slug: str
    purpose: str
    inputs: List[str]
    math: str = Field(description='The exact formulas, with contract specs.')
    html: str = Field(description='One self-contained HTML page: inline CSS and JS, no external requests, dark palette '
                                  '#050505 / #171717 / #EDEDEB with accent #FF6A1A, the risk line in the footer.')
    tests: List[str] = Field(description='Input and expected output pairs a person can check by hand.')


class MemberStoriesKit(BaseModel):
    review_request: str = Field(description='Short email asking members how the tools and room have helped their '
                                            'process, never their results.')
    permission_text: str = Field(description='What a member agrees to before a quote is used, with the disclosure.')
    wrapped_card: str = Field(description='Copy for a Trading Wrapped card: process stats only (sessions, stops placed '
                                          'before entry, trades sized from ATR). No P&L.')


# ---- Wave 3 ------------------------------------------------------------------------------
class AdSet(BaseModel):
    clip_title: str = Field(description='Which organic clip this ad runs.')
    headline: str = Field(description='Under 40 characters. No results, no urgency.')
    primary_text: str = Field(description='Under 125 characters. Points to a free tool, never the paid membership.')
    audience: str = Field(description='Interests and placements, e.g. futures trading, NinjaTrader, prop firms.')
    daily_budget_usd: int = Field(description='Between 30 and 50.')


class AdPlan(BaseModel):
    ad_sets: List[AdSet]
    test: str = Field(description='The one thing this week\'s ads test, and how we will know.')


class AffiliateKit(BaseModel):
    intro_email: str = Field(description='Email to affiliates: what to share and the rules (risk line, no results, '
                                         'disclose the affiliate link).')
    posts: List[str] = Field(description='Three ready-to-post captions for affiliates, each ending with the disclosure '
                                         '"I may earn a commission if you join through my link."')


class Screening(BaseModel):
    ticket_id: int
    summary: str = Field(description='Who they are and what they want from mentorship, in two sentences.')
    fit: Literal['good', 'maybe', 'not now']
    why: str
    questions: List[str] = Field(description='What to ask on the call.')
    reply: str = Field(description='Reply to the applicant: thanks, next step. Never promise outcomes.')


class Screenings(BaseModel):
    screenings: List[Screening]


class LocalizedClip(BaseModel):
    source_title: str
    title_es: str
    hook_es: str
    caption_es: str = Field(description='Natural Latin American Spanish. Translate only what Jack said; add nothing.')


class Localized(BaseModel):
    clips: List[LocalizedClip]


class PressNote(BaseModel):
    event: str
    quotes: List[str] = Field(description='Two or three short quotable lines from Jack about managing risk around this '
                                          'release: sizing, stops, volatility. No predictions, no direction, no trades.')
    pitch: str = Field(description='A short email offering Jack as a source on trader risk around the release.')


class PressAnswer(BaseModel):
    ticket_id: int
    answer: str = Field(description='Answer to the journalist\'s question in Jack\'s voice. Facts only from the brand brief.')


class PressAnswers(BaseModel):
    answers: List[PressAnswer]


class CatalogRetitle(BaseModel):
    video_id: str
    action: Literal['retitle', 'unlist']
    new_title: str = Field(description='Under 60 characters: market or topic + the takeaway, risk/stop/size/ticks words, '
                                       'never a dollar figure. Empty when the action is unlist.')
    first_lines: str = Field(description='Two lines for the top of the description: the takeaway, then the free tools line.')
    thumbnail_words: str = Field(description='3 words max for a v4 thumbnail. Empty when unlisting.')
    why: str = Field(description='One line: why this video gets this treatment.')


class CatalogWeek(BaseModel):
    videos: List[CatalogRetitle]
