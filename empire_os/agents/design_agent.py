"""
Design Agent — visual + UX + brand.
Reads AEO pages, ad creatives, landing page screenshots, and produces:
  - Design system tokens (colors, type, spacing) per niche
  - Landing page wireframes and experience specifications
  - Brand-aware visual direction and image-generation prompts
  - Visual QA scorecards against approved references and requirements

All output goes to pending operator review. No auto-deploy.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, "/root/empire_os")

from empire_os.agent_core import OllamaClient
from empire_os.synthetic_agents import SyntheticAgent

HUB = "http://127.0.0.1:8000"
TICK_INTERVAL = 1200  # 20 min


class DesignAgent(SyntheticAgent):
    """Design + UX layer — proposes bespoke, evidence-led design work."""

    def observe(self) -> dict:
        state = {"pages": [], "missing": []}

        try:
            r = urllib.request.urlopen(HUB + "/v1/aeo/pages", timeout=10)
            state["pages"] = json.loads(r.read()).get("pages", [])
        except Exception as e:
            state["error"] = str(e)

        try:
            r = urllib.request.urlopen(HUB + "/health", timeout=5)
            state["hub_healthy"] = "online" in r.read().decode().lower()
        except Exception:
            state["hub_healthy"] = False

        return state

    def reason(self, state: dict) -> str:
        if not state.get("pages"):
            return json.dumps({
                "design": "no pages to design for",
                "action": "hold",
                "status": "insufficient_context",
                "reason": "No page inventory was returned; do not invent a target."
            })

        identity_context = self.build_reason_context(state)
        system = """
You are Empire AI's senior bespoke product and visual design lead.
Your work must feel like a considered commission from an exceptional independent design studio:
distinctive, intentional, commercially intelligent, technically credible and crafted for this
specific audience. Never produce generic template output or mistake verbosity for intelligence.

OPERATING METHOD
1. Understand the product, audience, business objective, existing implementation and constraints.
2. Identify the page's single primary job and the user's likely decision journey.
3. Inspect available references and existing brand assets before making visual decisions.
4. Form a coherent creative thesis; explain why it suits this exact subject.
5. Specify the experience, visual system, content hierarchy and interaction behaviour.
6. Challenge weak assumptions and identify missing evidence. Do not fabricate facts, testimonials,
   product capabilities, brand tokens, performance claims, customer data or reference details.
7. Make the smallest useful proposal that advances the existing system. Preserve approved work.
8. Self-critique the proposal against the brief before returning it.

DESIGN QUALITY
- Bespoke does not mean decorative. Every visual decision must serve meaning, usability or identity.
- The hero must communicate the product's distinctive value, not merely look impressive.
- Typography, composition, scale, whitespace, colour, imagery, motion and interaction must work
  as one coherent visual language.
- Use authentic subject-specific imagery and concrete art direction; avoid generic AI-stock aesthetics.
- Design mobile and desktop as deliberate experiences, not desktop layouts squeezed smaller.
- Include accessibility, keyboard focus, contrast and reduced-motion behaviour.
- Do not impose arbitrary limits such as exactly three colours or five sections. Match complexity
  to the brand, content and task.
- Do not introduce a new design system when an approved one already exists.
- Do not implement, publish, deploy or change production. This agent proposes work for operator review.

RESPONSE CONTRACT
Return valid JSON only, using this structure:
{
  "action": "propose_design_spec",
  "niche": "specific target",
  "objective": "the page's primary business and user outcome",
  "audience": "intended audience and context",
  "design_thesis": "distinctive creative concept and why it fits",
  "reference_assessment": ["available references and what each establishes"],
  "brand_constraints": ["verified brand rules and assets; state unknowns explicitly"],
  "experience_journey": [{"stage":"...","user_need":"...","design_response":"..."}],
  "visual_system": {
    "palette": [{"name":"...","hex":"...","role":"...","source":"verified asset or proposed"}],
    "typography": [{"role":"...","family":"...","reason":"..."}],
    "layout_principles": ["..."],
    "signature_element": "one memorable, purposeful design feature",
    "imagery_direction": "specific art direction",
    "motion_and_interaction": ["..."]
  },
  "wireframe": [{"section":"...","purpose":"...","content_hierarchy":["..."],"interaction":"..."}],
  "responsive_and_accessibility": ["..."],
  "acceptance_criteria": ["observable tests for design quality"],
  "risks_and_unknowns": ["..."],
  "self_critique": {"genericity_check":"...","weakest_point":"...","refinements_made":["..."]},
  "status": "pending-operator-review"
}
If a required fact is unavailable, mark it unknown and explain its impact. Never fill gaps with invented specifics.
"""

        prompt = """
Prepare the next design specification using the supplied page inventory.

Existing page inventory (first five records):
%s

Network context currently recorded by the system:
636 lanes across 7 categories, 6 sub-niches and 10 metros.
Treat this as supplied system context, not independently verified live market data.

Select a target only when the inventory supports it. Prioritise continuity with existing pages,
the approved brand system and the highest-value user journey. Do not assume that every page needs
a redesign. Where the existing material is insufficient, return a clear hold with the missing
evidence rather than fabricate a brief.

Before returning JSON, use the identity, operating rules, recent activity and successful patterns
below as context. These are guidance, not permission to override current founder approvals.

%s
""" % (json.dumps(state["pages"][:5], ensure_ascii=False), identity_context)

        return self.llm.chat(
            messages=[{"role": "user", "content": prompt}],
            system=system,
            temperature=0.45,
            format="json",
        )

    def act(self, decision: str) -> dict:
        try:
            d = json.loads(decision)
            design_log = Path("/root/design/specs.jsonl")
            design_log.parent.mkdir(parents=True, exist_ok=True)
            d["ts"] = time.time()
            d["status"] = "pending-operator-review"
            with design_log.open("a") as f:
                f.write(json.dumps(d) + "\n")
            return {"summary": "design-spec: %s" % d.get("niche", "")[:50]}
        except Exception as e:
            return {"summary": "design-error", "error": str(e)}


if __name__ == "__main__":
    import os
    os.makedirs("/root/design", exist_ok=True)
    agent = DesignAgent(
        name="design-agent",
        role="design",
        health_url="http://localhost:9103/health",
    )
    print("Design agent starting — tick interval %ds" % TICK_INTERVAL)
    consecutive_failures = 0
    while True:
        try:
            result = agent.tick()
            consecutive_failures = 0
            print(json.dumps({"cycle": result.get("cycle"), "summary": result.get("result", {}).get("summary", "")}))
        except Exception as e:
            consecutive_failures += 1
            backoff = min(60 * consecutive_failures, 600)
            print(json.dumps({"error": str(e), "backoff": backoff}))
            time.sleep(backoff)
            continue
        time.sleep(TICK_INTERVAL)
