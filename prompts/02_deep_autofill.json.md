TASK: Generate deep brand/audience fields based on core profile. Return JSON ONLY.

INPUT:
- expert_niche
- expert_product
- expert_goal
- target_segment
- expert_superpower
- target_pains_text

OUTPUT JSON ONLY with keys:
{
  "expert_archetype": "...",
  "expert_tov": "...",
  "target_inner_dialogue": "...",
  "target_desired_state": "...",
  "target_fears": "...",
  "emotional_traps": "...",
  "action_triggers": "..."
}

CONSTRAINTS:
- The output values must be written in Ukrainian.
- Make target_inner_dialogue a first-person quote ("Я...") that feels real.
- Keep each field 1-3 sentences, not essays.
- Return JSON only, with no extra keys.

PROFILE:
expert_niche: {{expert_niche}}
expert_product: {{expert_product}}
expert_goal: {{expert_goal}}
target_segment: {{target_segment}}
expert_superpower: {{expert_superpower}}
target_pains_text: {{target_pains_text}}
