"""Built-in probes. Every probe ships as status="draft" until a human reviews it against a live run."""
from . import checks, diagrams, drawing, editing, elements, env, exchange, followup, project, sessions, threads

PROBES = env.PROBES + project.PROBES + sessions.PROBES + threads.PROBES + elements.PROBES + diagrams.PROBES + editing.PROBES + drawing.PROBES + checks.PROBES + followup.PROBES + exchange.PROBES
