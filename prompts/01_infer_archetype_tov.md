TASK: Infer expert_archetype and expert_tov for a creator/expert based on their core profile.

INPUT (Ukrainian text fields):
- expert_niche
- expert_product
- expert_goal
- target_segment
- expert_superpower
- target_pains_text

OUTPUT: Return JSON ONLY with keys:
{
  "expert_archetype": "...",
  "expert_tov": "..."
}

CONSTRAINTS:
- expert_archetype must be one of: "Маг", "Експерт", "Бунтар", "Опікун", "Творець", "Правитель", "Дослідник", "Славний малий", "Коханець", "Жартівник", "Герой", "Невинний".
- expert_tov must be one of: "Зухвало", "М'яко", "Естетично", "Професійно", "Провокативно", "Дружньо", "Гумористично".
- Choose the best single option for each.
- No additional keys.
- Output values must be Ukrainian strings exactly matching the allowed options.

PROFILE:
expert_niche: {{expert_niche}}
expert_product: {{expert_product}}
expert_goal: {{expert_goal}}
target_segment: {{target_segment}}
expert_superpower: {{expert_superpower}}
target_pains_text: {{target_pains_text}}
