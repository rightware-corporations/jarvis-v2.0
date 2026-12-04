"""Opt-in bounded direct-network research for the single-operator synthetic delivery lab.
No proxy fallback, no login, no shell, no new inference engine.
"""
import math
import re
import threading
import time

from rightware.agent.web import HttpxFetcher, WebRefused
from rightware.research.provenance import static_problem
from rightware.research.toolkit import ResearchToolkit


class ResearchWindow:
    def __init__(self, *, authorization, started, minutes, owners, static_owner=None,
                 clock=time.time, max_hops=150):
        if not isinstance(authorization, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", authorization):
            raise ValueError("requires a non-secret network authorization reference")
        if static_owner is not None or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}=lab:[a-zA-Z0-9_.-]{1,48}", owners):
            raise ValueError("public research lab requires one synthetic operator")
        now = clock()
        if (started is None or not math.isfinite(started) or not math.isfinite(minutes)
                or not 1 <= minutes <= 58 or not started <= now < started + minutes * 60):
            raise ValueError("invalid or expired research window (1..58 minutes)")
        self.deadline = started + minutes * 60
        self.clock, self.max_hops = clock, max_hops
        self.hops = 0
        self._lock = threading.Lock()

    def guard(self, url):
        # Called by existing HttpxFetcher before initial URL and every redirect.
        # Counts attempted hops; does not renew on a new question.
        with self._lock:
            if self.clock() >= self.deadline or self.hops >= self.max_hops:
                raise WebRefused("research window expired or network budget exhausted")
            problem = static_problem(url)
            if problem:
                raise WebRefused(problem)
            self.hops += 1

    def toolkit(self):
        return ResearchToolkit(HttpxFetcher(url_guard=self.guard))
