"""Labeled mock data for the UI layer.

This is NOT real data and NOT the review_deck() service. It mirrors the shape in
handbook/CONTRACTS.md so templates can be built before Faris's models land.
Replace the accessors below with scoped ORM queries once models exist.
"""

MOCK_LABEL = "Mock data · demo fixture"

REVIEWERS = [
    {"id": 1, "name": "Maya Chen", "role": "Head of Product", "records": 3, "decks": 2,
     "quote": "Strengthen the link between each initiative and the business outcome.",
     "quote_deck": "Q1 product strategy", "quote_date": "Dec 8, 2026"},
    {"id": 2, "name": "Daniel Park", "role": "Design Lead", "records": 2, "decks": 2,
     "quote": "Reduce the detail on the roadmap slide so the main story is easier to follow.",
     "quote_deck": "Q1 product strategy", "quote_date": "Dec 7, 2026"},
    {"id": 3, "name": "Sofia Ramirez", "role": "Product Manager", "records": 2, "decks": 2,
     "quote": "Make the final ask more specific: what decision do you need from leadership?",
     "quote_deck": "Q1 product strategy", "quote_date": "Dec 7, 2026"},
    {"id": 4, "name": "Alex Thompson", "role": "Strategy Lead", "records": 2, "decks": 2,
     "quote": "Bring the market opportunity forward. That's the context that makes the rest click.",
     "quote_deck": "Series A investor pitch", "quote_date": "Dec 4, 2026"},
]

DECKS = [
    {"id": 1, "title": "Q1 product strategy", "category": "Product & strategy",
     "filename": "q1-product-strategy.pptx", "slides": 18, "uploaded": "Dec 7, 2026",
     "status": "ready", "records": 3},
    {"id": 2, "title": "Series A investor pitch", "category": "Fundraising",
     "filename": "series-a-pitch.pptx", "slides": 24, "uploaded": "Dec 4, 2026",
     "status": "ready", "records": 2},
    {"id": 3, "title": "Customer discovery findings", "category": "Research",
     "filename": "customer-discovery.pptx", "slides": 16, "uploaded": "Dec 1, 2026",
     "status": "ready", "records": 1},
    {"id": 4, "title": "2027 roadmap proposal", "category": "Planning",
     "filename": "2027-roadmap.pptx", "slides": 22, "uploaded": "Nov 28, 2026",
     "status": "ready", "records": 1},
    {"id": 5, "title": "Brand positioning workshop", "category": "Brand",
     "filename": "brand-positioning.pptx", "slides": 14, "uploaded": "Nov 24, 2026",
     "status": "ready", "records": 1},
    {"id": 6, "title": "November team retrospective", "category": "Team",
     "filename": "nov-retrospective.pptx", "slides": 12, "uploaded": "Nov 20, 2026",
     "status": "ready", "records": 1},
]

RECORDS = [
    {"date": "DEC 08, 2026", "session": "Leadership review", "reviewer": "Maya Chen",
     "role": "Head of Product", "when": "Today · 10:30 AM",
     "note": "The priorities are clear and the customer quotes make the problem tangible. "
             "Strengthen the link between each initiative and the business outcome. "
             "I'd also like to see what we are not prioritizing this quarter."},
    {"date": "DEC 07, 2026", "session": "Team rehearsal", "reviewer": "Daniel Park",
     "role": "Design Lead", "when": "Yesterday · 3:00 PM",
     "note": "The opening is much stronger. Reduce the detail on the roadmap slide so the main "
             "story is easier to follow. Move implementation notes to the appendix and leave "
             "more time for discussion."},
    {"date": "DEC 07, 2026", "session": "Peer review", "reviewer": "Sofia Ramirez",
     "role": "Product Manager", "when": "Yesterday · 11:00 AM",
     "note": "A compelling direction overall. Define the success metrics earlier, and make the "
             "final ask more specific: what decision do you need from leadership?"},
]

QUESTIONS = [
    ("Story & structure", "What is the one idea you want your audience to remember after this presentation?", "Slides 1–3"),
    ("Audience", "Why does this problem matter to this specific audience, right now?", "Slides 2–4"),
    ("Evidence", "Which customer evidence most strongly supports your proposed priorities?", "Slides 4–6"),
    ("Clarity", "Could someone outside the product team explain your strategy after slide 7?", "Slide 7"),
    ("Prioritization", "What did you choose not to do, and why are these the right trade-offs?", "Slides 8–9"),
    ("Success metrics", "How will you measure whether each initiative has been successful?", "Slides 10–11"),
    ("Feasibility", "Do the timeline and team capacity support the scope you are proposing?", "Slides 12–13"),
    ("Risk", "What is the biggest assumption in your plan, and how will you test it?", "Slide 14"),
    ("Differentiation", "What makes this approach more compelling than the alternatives?", "Slides 15–16"),
    ("The ask", "What specific decision or commitment do you need from the room?", "Slides 17–18"),
]

GUIDES = [
    {"category": "Slide design", "n": "01", "title": "One slide. One job.",
     "blurb": "Reduce the noise and make your main point impossible to miss.", "read": "4 min read"},
    {"category": "Feedback", "n": "02", "title": "Ask for better feedback",
     "blurb": "Move beyond “looks good” with questions that invite useful answers.", "read": "5 min read"},
    {"category": "Delivery", "n": "03", "title": "Rehearse for the room",
     "blurb": "Practice your transitions, your timing, and the questions you might face.", "read": "7 min read"},
]

CHECKLIST = [
    "One clear takeaway",
    "Evidence behind your key claims",
    "A specific ask for your audience",
    "Time for questions and discussion",
]


def get_deck(deck_id):
    return next((d for d in DECKS if d["id"] == deck_id), None)
