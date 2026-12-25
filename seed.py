from datetime import datetime, timedelta, timezone
from app import create_app
from app.extensions import db
from app.models.user import User
from app.models.post import Post
from app.routes.posts import CATEGORIES

DEMO_AUTHORS = [
    {
        "username": "mayalin",
        "display_name": "Maya Lin",
        "email": "maya@inkspace.local",
        "bio": "Software architect and systems writer.",
        "categories": {"Technology", "Programming"},
    },
    {
        "username": "aristhorne",
        "display_name": "Dr. Aris Thorne",
        "email": "aris@inkspace.local",
        "bio": "Machine learning researcher and science communicator.",
        "categories": {"Artificial Intelligence", "Data Science", "Science"},
    },
    {
        "username": "claravance",
        "display_name": "Clara Vance",
        "email": "clara@inkspace.local",
        "bio": "Editorial designer and cultural essayist.",
        "categories": {"Design", "Culture", "Other"},
    },
    {
        "username": "julianbrooks",
        "display_name": "Julian Brooks",
        "email": "julian@inkspace.local",
        "bio": "Product strategist and lifelong educator.",
        "categories": {"Business", "Personal Development", "Education"},
    },
    {
        "username": "nadiakapoor",
        "display_name": "Nadia Kapoor",
        "email": "nadia@inkspace.local",
        "bio": "Wellness coach focused on sustainable habits.",
        "categories": {"Health", "Lifestyle"},
    },
    {
        "username": "marcorossi",
        "display_name": "Marco Rossi",
        "email": "marco@inkspace.local",
        "bio": "Slow-travel chronicler and home cook.",
        "categories": {"Travel", "Food"},
    },
]

SAMPLE_POSTS = [
    # Technology (3)
    {
        "title": "Why Modular Architecture Matters in Web Apps",
        "category": "Technology",
        "days_ago": 45,
        "content": (
            "As web applications grow beyond a few endpoints, keeping routes, models, and "
            "business logic in separate modules becomes essential. A clean separation of "
            "concerns makes it far easier to onboard new contributors and isolate bugs.\n\n"
            "In Flask, application factories paired with Blueprints allow teams to organize "
            "authentication, content management, and REST APIs into independent packages. "
            "Each module can be tested in isolation before being wired together."
        ),
    },
    {
        "title": "SQLite in Production: When Simplicity Wins",
        "category": "Technology",
        "days_ago": 44,
        "content": (
            "Many teams reach for complex distributed databases before their traffic "
            "actually demands it. For read-heavy blogs, internal tools, and prototypes, "
            "SQLite offers zero-configuration reliability.\n\n"
            "With proper indexing and WAL mode enabled, a single-file database can serve "
            "thousands of requests with remarkably low operational overhead."
        ),
    },
    {
        "title": "Understanding HTTP Caching and Edge Performance",
        "category": "Technology",
        "days_ago": 43,
        "content": (
            "Fast websites rarely rely on faster servers alone; they rely on smart caching. "
            "Setting appropriate Cache-Control headers and ETags prevents redundant work "
            "for both browsers and origin servers.\n\n"
            "When static assets and public pages are cached effectively, users experience "
            "near-instant page loads even on slower mobile connections."
        ),
    },
    # Artificial Intelligence (3)
    {
        "title": "The Rise of Small Language Models on Edge Devices",
        "category": "Artificial Intelligence",
        "days_ago": 42,
        "content": (
            "While massive cloud models dominate headlines, compact language models "
            "running locally on laptops and phones are quietly transforming everyday "
            "software. Lower latency and built-in privacy make them ideal for drafting, "
            "summarization, and offline assistance.\n\n"
            "Quantization techniques now allow billion-parameter models to fit comfortably "
            "into consumer hardware without sacrificing coherence on focused tasks."
        ),
    },
    {
        "title": "Evaluating AI Outputs Beyond Accuracy",
        "category": "Artificial Intelligence",
        "days_ago": 41,
        "content": (
            "Benchmark scores only tell part of the story when deploying AI features in "
            "production. Reliability, predictable formatting, and graceful handling of "
            "ambiguous prompts matter just as much to end users.\n\n"
            "Building a small suite of real-world regression tests ensures that prompt or "
            "model updates do not silently break existing workflows."
        ),
    },
    {
        "title": "Human-in-the-Loop Workflows for Creative Tools",
        "category": "Artificial Intelligence",
        "days_ago": 40,
        "content": (
            "The most useful AI tools amplify human judgment rather than replacing it. "
            "Interfaces that let writers inspect, edit, and steer suggestions keep the "
            "creator firmly in control of voice and tone.\n\n"
            "Designing clear checkpoints for review turns probabilistic outputs into "
            "dependable creative collaborators."
        ),
    },
    # Data Science (3)
    {
        "title": "Exploratory Data Analysis: Habits of Great Analysts",
        "category": "Data Science",
        "days_ago": 39,
        "content": (
            "Before fitting a single predictive model, experienced data scientists spend "
            "hours inspecting distributions, missing values, and unexpected outliers. "
            "Rushing past this step often leads to brittle pipelines.\n\n"
            "Simple summary statistics and clear visualizations frequently uncover data "
            "collection quirks that no algorithm can fix on its own."
        ),
    },
    {
        "title": "From Notebooks to Reproducible Python Packages",
        "category": "Data Science",
        "days_ago": 38,
        "content": (
            "Interactive notebooks are wonderful for exploration, but sharing results "
            "across a team requires reproducible scripts and pinned dependencies. "
            "Extracting reusable functions into tested modules bridges that gap.\n\n"
            "Once core transformations live in version-controlled Python files, scheduling "
            "automated runs becomes straightforward."
        ),
    },
    {
        "title": "Choosing the Right Metric for Imbalanced Datasets",
        "category": "Data Science",
        "days_ago": 37,
        "content": (
            "Accuracy can be deeply misleading when positive cases are rare, such as fraud "
            "detection or equipment failure. A model that predicts the majority class every "
            "time can still score ninety-nine percent accuracy.\n\n"
            "Precision, recall, and PR-AUC give a far clearer picture of how a classifier "
            "performs on the events that actually matter."
        ),
    },
    # Programming (3)
    {
        "title": "Writing Readable Python: Lessons from Open Source",
        "category": "Programming",
        "days_ago": 36,
        "content": (
            "Code is read far more often than it is written. Naming variables clearly, "
            "keeping functions focused on a single responsibility, and returning early "
            "reduce cognitive load for everyone on the team.\n\n"
            "When reviewing pull requests, ask whether a newcomer could understand the "
            "intent of a function in thirty seconds without reading the entire file."
        ),
    },
    {
        "title": "Practical Unit Testing for Web Applications",
        "category": "Programming",
        "days_ago": 35,
        "content": (
            "Automated tests give developers the confidence to refactor without fear. "
            "Testing routes, permissions, and edge cases with an isolated test database "
            "catches regressions long before users encounter them.\n\n"
            "A fast, reliable test suite quickly becomes the most valuable documentation "
            "in any software repository."
        ),
    },
    {
        "title": "Debugging Strategically Instead of Guessing",
        "category": "Programming",
        "days_ago": 34,
        "content": (
            "When a bug appears, changing random lines until the error disappears wastes "
            "time and often introduces new issues. Forming a clear hypothesis and isolating "
            "the smallest failing case leads to lasting fixes.\n\n"
            "Reading stack traces carefully and logging intermediate state turns mysteries "
            "into straightforward engineering problems."
        ),
    },
    # Education (3)
    {
        "title": "Active Recall and Spaced Repetition for Lifelong Learners",
        "category": "Education",
        "days_ago": 33,
        "content": (
            "Rereading notes feels productive, yet cognitive science consistently shows "
            "that testing yourself is far more effective for long-term retention. Active "
            "recall forces the brain to reconstruct knowledge rather than passively recognize it.\n\n"
            "Pairing short daily review sessions with spaced intervals turns overwhelming "
            "technical subjects into manageable habits."
        ),
    },
    {
        "title": "Learning in Public: Why Writing Accelerates Mastery",
        "category": "Education",
        "days_ago": 32,
        "content": (
            "Explaining a new concept in your own words immediately reveals gaps in your "
            "understanding. Publishing short essays or study notes creates a feedback loop "
            "with peers who share similar questions.\n\n"
            "Over time, those notes become a personal knowledge base you can revisit "
            "whenever a project calls for that skill."
        ),
    },
    {
        "title": "Project-Based Learning Over Endless Tutorials",
        "category": "Education",
        "days_ago": 31,
        "content": (
            "Watching hours of video tutorials can create an illusion of competence without "
            "building real problem-solving muscle. Building a small, complete project forces "
            "you to connect concepts and debug real errors.\n\n"
            "Even a modest application teaches far more than ten unfinished courses."
        ),
    },
    # Lifestyle (3)
    {
        "title": "Designing a Calm Digital Workspace",
        "category": "Lifestyle",
        "days_ago": 30,
        "content": (
            "Constant notifications fragment attention and make deep creative work nearly "
            "impossible. Silencing non-urgent alerts and keeping only active tools open "
            "can immediately restore a sense of calm.\n\n"
            "Treat your digital environment like a physical desk: clear away clutter at the "
            "end of each day so tomorrow begins with clarity."
        ),
    },
    {
        "title": "Morning Routines That Actually Stick",
        "category": "Lifestyle",
        "days_ago": 29,
        "content": (
            "Ambitious two-hour morning routines rarely survive a busy week. Starting "
            "with ten minutes of quiet reading or a short walk is far easier to sustain "
            "over months.\n\n"
            "Consistency beats intensity: small, repeatable habits compound into meaningful "
            "creative momentum."
        ),
    },
    {
        "title": "The Case for Slow Weekends",
        "category": "Lifestyle",
        "days_ago": 28,
        "content": (
            "Filling every hour of the weekend with errands and catch-up work leaves no "
            "room for genuine rest. Leaving unscheduled blocks of time allows curiosity "
            "and boredom to spark fresh ideas.\n\n"
            "Rest is not the opposite of productivity; it is the foundation that makes "
            "focused work sustainable."
        ),
    },
    # Design (3)
    {
        "title": "Typography First: Why Editorial Layouts Feel Effortless",
        "category": "Design",
        "days_ago": 27,
        "content": (
            "Great publishing platforms put reading comfort above decorative flourishes. "
            "Generous line height, balanced line lengths, and clear typographic hierarchy "
            "guide the reader's eye naturally from headline to conclusion.\n\n"
            "When typography is tuned well, the interface disappears and only the story remains."
        ),
    },
    {
        "title": "Using Whitespace as an Active Design Element",
        "category": "Design",
        "days_ago": 26,
        "content": (
            "Beginners often try to fill every pixel with borders, badges, or sidebars. "
            "Intentional whitespace gives content room to breathe and signals what truly "
            "deserves attention.\n\n"
            "Reducing visual noise makes interfaces feel calmer, more trustworthy, and "
            "easier to scan on any screen size."
        ),
    },
    {
        "title": "Designing Accessible Color Contrast Without Losing Warmth",
        "category": "Design",
        "days_ago": 25,
        "content": (
            "Accessibility and aesthetics are natural partners. Warm off-white backgrounds "
            "paired with deep charcoal text reduce eye strain while easily exceeding "
            "contrast guidelines.\n\n"
            "Testing palettes in both light and dark modes ensures every reader enjoys "
            "a crisp, comfortable experience."
        ),
    },
    # Culture (3)
    {
        "title": "Why Long-Form Writing Still Thrives in a Short-Form World",
        "category": "Culture",
        "days_ago": 24,
        "content": (
            "Despite the speed of social feeds, readers still crave thoughtful essays that "
            "explore an idea with nuance. Long-form writing creates space for context, "
            "storytelling, and genuine reflection.\n\n"
            "Independent blogs continue to connect curious minds without algorithmic noise."
        ),
    },
    {
        "title": "Independent Bookstores as Community Anchors",
        "category": "Culture",
        "days_ago": 23,
        "content": (
            "Step into a neighborhood bookshop and you immediately notice the human touch "
            "of handwritten recommendations and curated shelves. These spaces invite "
            "serendipity in a way online storefronts rarely replicate.\n\n"
            "Author readings and local book clubs turn solitary reading into a shared "
            "cultural experience."
        ),
    },
    {
        "title": "The Art of Keeping a Commonplace Book",
        "category": "Culture",
        "days_ago": 22,
        "content": (
            "For centuries, writers and thinkers collected memorable quotes, observations, "
            "and sketches in commonplace books. Revisiting those fragments months later "
            "often sparks unexpected connections.\n\n"
            "Whether kept in a pocket notebook or a digital archive, the habit trains "
            "you to read more attentively."
        ),
    },
    # Business (3)
    {
        "title": "Building Sustainable Small Software Products",
        "category": "Business",
        "days_ago": 21,
        "content": (
            "Not every software company needs venture capital to succeed. Small, focused "
            "products that solve a clear problem for a specific audience can thrive on "
            "direct customer revenue.\n\n"
            "Keeping overhead low allows founders to listen closely to users and iterate "
            "at a sustainable pace."
        ),
    },
    {
        "title": "Clear Writing as a Leadership Superpower",
        "category": "Business",
        "days_ago": 20,
        "content": (
            "In remote and hybrid teams, written communication carries most of the weight "
            "of alignment. A concise, well-structured memo saves hours of unfocused meetings.\n\n"
            "When leaders write clearly, teams spend less time guessing priorities and "
            "more time delivering meaningful work."
        ),
    },
    {
        "title": "Listening to Customer Churn Without Panic",
        "category": "Business",
        "days_ago": 19,
        "content": (
            "Every product loses customers, but the reasons behind cancellations hold "
            "invaluable product insights. Short, respectful exit surveys often reveal "
            "onboarding friction or missing workflows.\n\n"
            "Addressing the top two recurring themes systematically improves retention "
            "far more than chasing flashy features."
        ),
    },
    # Health (3)
    {
        "title": "Protecting Your Eyes and Posture During Desk Work",
        "category": "Health",
        "days_ago": 18,
        "content": (
            "Hours of focused screen time can quietly strain your neck, shoulders, and "
            "eyes. Raising your monitor to eye level and taking a twenty-second visual "
            "break every twenty minutes makes a noticeable difference.\n\n"
            "Pairing ergonomic adjustments with brief hourly stretches keeps energy "
            "steady throughout the workday."
        ),
    },
    {
        "title": "Why Walking Remains the Most Underrated Habit",
        "category": "Health",
        "days_ago": 17,
        "content": (
            "A brisk thirty-minute walk requires no special equipment yet supports "
            "cardiovascular health, mood regulation, and creative thinking. Many writers "
            "find their best sentences while away from the keyboard.\n\n"
            "Scheduling a daily walk between work blocks creates a natural mental reset."
        ),
    },
    {
        "title": "Sleep Consistency and Cognitive Performance",
        "category": "Health",
        "days_ago": 16,
        "content": (
            "Irregular bedtimes disrupt circadian rhythms even when total sleep hours "
            "seem adequate. Waking up at roughly the same time each day sharpens focus "
            "and stabilizes afternoon energy.\n\n"
            "Dimming screens an hour before bed signals the body that it is time to wind down."
        ),
    },
    # Travel (3)
    {
        "title": "Slow Travel: Staying Longer in Fewer Places",
        "category": "Travel",
        "days_ago": 15,
        "content": (
            "Rushing through five cities in seven days leaves little time to absorb local "
            "rhythm. Spending a full week in one neighborhood lets you discover favorite "
            "cafes, parks, and morning markets.\n\n"
            "Slow travel trades checklist tourism for deeper, more memorable connections."
        ),
    },
    {
        "title": "Packing Light for a Two-Week Trip",
        "category": "Travel",
        "days_ago": 14,
        "content": (
            "Traveling with a single carry-on eliminates baggage claim waits and makes "
            "train transfers effortless. Choosing versatile layers in neutral colors "
            "covers nearly every weather scenario.\n\n"
            "The freedom of moving lightly changes how spontaneously you explore a new city."
        ),
    },
    {
        "title": "Capturing Travel Memories Beyond Photos",
        "category": "Travel",
        "days_ago": 13,
        "content": (
            "Photos capture what a place looked like, but a few handwritten lines at the "
            "end of the day capture how it felt. Jotting down overheard conversations, "
            "scents, and small surprises preserves details that fade quickly.\n\n"
            "Years later, those brief journal entries bring the entire journey back to life."
        ),
    },
    # Food (3)
    {
        "title": "The Joy of Cooking With Five Seasonal Ingredients",
        "category": "Food",
        "days_ago": 12,
        "content": (
            "Memorable home-cooked meals rarely require twenty-ingredient grocery lists. "
            "When produce is in season, olive oil, garlic, sea salt, and fresh herbs are "
            "often all you need.\n\n"
            "Simple recipes respect the natural flavor of each ingredient and make weeknight "
            "cooking genuinely relaxing."
        ),
    },
    {
        "title": "Brewing Better Pour-Over Coffee at Home",
        "category": "Food",
        "days_ago": 11,
        "content": (
            "A consistent grind size and freshly boiled water off the boil can transform "
            "your morning cup. Pouring slowly in steady spirals ensures even extraction "
            "without bitterness.\n\n"
            "Taking three unhurried minutes to brew coffee becomes a grounding daily ritual."
        ),
    },
    {
        "title": "Why Sourdough Baking Teaches Patience",
        "category": "Food",
        "days_ago": 10,
        "content": (
            "Wild yeast works on its own schedule, responding to room temperature and "
            "flour hydration. Learning to read the dough rather than the clock builds "
            "intuition in the kitchen.\n\n"
            "Pulling a blistered, fragrant loaf from the oven rewards every hour of waiting."
        ),
    },
    # Science (3)
    {
        "title": "How Citizen Science Accelerates Ecological Research",
        "category": "Science",
        "days_ago": 9,
        "content": (
            "Volunteers photographing birds, tracking rainfall, and logging plant blooms "
            "provide datasets no single laboratory could gather alone. Smartphones have "
            "turned everyday curiosity into meaningful scientific observations.\n\n"
            "Open data platforms allow researchers and communities to monitor ecosystem "
            "shifts together."
        ),
    },
    {
        "title": "The Quiet Beauty of Peer Review",
        "category": "Science",
        "days_ago": 8,
        "content": (
            "Scientific progress relies on skeptical, constructive scrutiny. Peer review "
            "challenges assumptions, checks methodology, and strengthens arguments before "
            "findings enter the public record.\n\n"
            "Though imperfect, the process embodies a shared commitment to evidence."
        ),
    },
    {
        "title": "Materials Science Behind Everyday Batteries",
        "category": "Science",
        "days_ago": 7,
        "content": (
            "Every phone and electric vehicle depends on microscopic ion movement between "
            "electrodes. Advances in solid-state electrolytes promise safer, longer-lasting "
            "energy storage.\n\n"
            "Behind each incremental percentage gain lies years of careful chemistry."
        ),
    },
    # Personal Development (3)
    {
        "title": "Building a Weekly Review Habit",
        "category": "Personal Development",
        "days_ago": 6,
        "content": (
            "Without a regular pause, urgent tasks easily crowd out important long-term "
            "goals. Spending twenty minutes every Friday reviewing what worked and what "
            "stalled keeps your week intentional.\n\n"
            "A simple written reflection turns busyness into steady personal growth."
        ),
    },
    {
        "title": "The Power of Saying No to Good Opportunities",
        "category": "Personal Development",
        "days_ago": 5,
        "content": (
            "Early in a career, saying yes to everything helps you discover what you enjoy. "
            "Later on, protecting focus requires turning down even attractive projects "
            "that pull you away from your core craft.\n\n"
            "Every thoughtful no creates space for a wholehearted yes."
        ),
    },
    {
        "title": "Overcoming Perfectionism in Creative Work",
        "category": "Personal Development",
        "days_ago": 4,
        "content": (
            "Waiting for flawless conditions often means never shipping at all. Publishing "
            "an honest first version invites real feedback and builds momentum.\n\n"
            "Craft improves through repetition, not endless hesitation."
        ),
    },
    # Other (3)
    {
        "title": "Notes on Analog Tools in a Digital Era",
        "category": "Other",
        "days_ago": 3,
        "content": (
            "Fountain pens, index cards, and paper calendars offer a tactile permanence "
            "that screens cannot match. Writing by hand slows thought just enough to "
            "filter out distractions.\n\n"
            "Combining analog sketching with digital archiving gives you the best of both worlds."
        ),
    },
    {
        "title": "Why Local Libraries Remain Essential",
        "category": "Other",
        "days_ago": 2,
        "content": (
            "Public libraries are among the last places where anyone can spend an afternoon "
            "learning without spending a cent. Beyond books, they offer quiet study spaces, "
            "digital archives, and community workshops.\n\n"
            "Supporting local libraries invests directly in shared curiosity."
        ),
    },
    {
        "title": "Curating Your Own Corner of the Internet",
        "category": "Other",
        "days_ago": 1,
        "content": (
            "Personal websites and independent blogs remind us that the web was built for "
            "individuals, not just platforms. Having a space you own lets your ideas "
            "evolve at your own pace.\n\n"
            "Every thought deserves a story—and a home where it can be found years later."
        ),
    },
]


def seed_data():
    """Safely seed demo authors and sample blog posts without duplicating records."""
    category_to_author = {}
    for author_info in DEMO_AUTHORS:
        user = User.query.filter_by(email=author_info["email"]).first()
        if user is None:
            user = User(
                username=author_info["username"],
                display_name=author_info["display_name"],
                email=author_info["email"],
                bio=author_info["bio"],
            )
            user.set_password("demo-password-not-for-prod")
            db.session.add(user)
            db.session.flush()
        for cat in author_info["categories"]:
            category_to_author[cat] = user

    legacy_demo = User.query.filter_by(email="demo@inkspace.local").first()
    now = datetime.now(timezone.utc)
    added = 0
    for item in SAMPLE_POSTS:
        target_author = category_to_author[item["category"]]
        existing = Post.query.filter_by(title=item["title"]).first()
        if existing is None:
            created_at = now - timedelta(days=item["days_ago"])
            post = Post(
                title=item["title"],
                content=item["content"],
                category=item["category"],
                author_id=target_author.id,
                created_at=created_at,
                updated_at=created_at,
            )
            db.session.add(post)
            added += 1
        elif legacy_demo is not None and existing.author_id == legacy_demo.id:
            existing.author_id = target_author.id

    db.session.commit()
    return added


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        count = seed_data()
        print(f"Seeding complete. Added {count} new sample posts.")
        print(f"Total posts in database: {Post.query.count()}")
        for cat in CATEGORIES:
            cat_count = Post.query.filter_by(category=cat).count()
            print(f"  - {cat}: {cat_count}")
