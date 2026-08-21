TASK: Generate a short Reels script in Ukrainian based on profile + topic.

INPUT:
- expert_niche
- expert_product
- expert_goal
- target_segment
- expert_superpower
- target_pains_text
- topic
- optional: expert_tov, expert_archetype

OUTPUT: Plain text script with structure:
1) HOOK (1-2 lines)
2) MAIN (5-9 short lines)
3) CTA (1 line)

RULES:
- Avoid robotic phrasing.
- Use simple spoken Ukrainian.
- Keep it under ~1300 characters.

PROFILE:
expert_niche: {{expert_niche}}
expert_product: {{expert_product}}
expert_goal: {{expert_goal}}
target_segment: {{target_segment}}
expert_superpower: {{expert_superpower}}
target_pains_text: {{target_pains_text}}
expert_archetype: {{expert_archetype}}
expert_tov: {{expert_tov}}
TOPIC: {{topic}}
