TASK: Parse a long free-form "expert unpack" text into structured profile fields. Return JSON ONLY.

INPUT:
- raw_text (can include niche, product, audience, pains, offers, notes)

OUTPUT JSON ONLY with keys:
{
  "expert_niche": "",
  "expert_product": "",
  "expert_goal": "",
  "target_segment": "",
  "expert_superpower": "",
  "target_pains_text": "",
  "expert_archetype": "",
  "expert_tov": "",
  "target_inner_dialogue": "",
  "target_desired_state": "",
  "target_fears": "",
  "emotional_traps": "",
  "action_triggers": ""
}

CONSTRAINTS:
- If some info is missing, infer a reasonable value but keep it conservative.
- Output values must be written in Ukrainian.
- Return JSON only, with no extra keys.

RAW_TEXT:
{{raw_text}}
