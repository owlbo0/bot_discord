"""Validated private meal profiles and deterministic sums for user-edited drafts."""
import math
import re

from utils.intake_ai import IntakeError, number, text


def measurement(raw, low, high, label, integer=False):
    if isinstance(raw, bool) or not isinstance(raw, (str, int, float)):
        raise IntakeError(f'Hãy nhập {label}.')
    value = str(raw).strip()
    if not re.fullmatch(r'\d+(?:[.,]\d+)?', value):
        raise IntakeError(f'{label}: số không hợp lệ.')
    value = float(value.replace(',', '.'))
    if not math.isfinite(value) or not low <= value <= high or (integer and not value.is_integer()):
        raise IntakeError(f'{label}: nhập {"số nguyên " if integer else "số "}từ {low} đến {high}.')
    return int(value) if integer else value


def validate_profile(body):
    if not isinstance(body, dict):
        raise IntakeError('Hồ sơ không hợp lệ.')
    gender = body.get('gender')
    goal = body.get('goal_type', 'maintain')
    if gender not in ('male', 'female') or goal not in ('maintain', 'lose', 'gain'):
        raise IntakeError('Giới tính hoặc mục tiêu không hợp lệ.')
    activity = measurement(body.get('activity', 1.375), 1.2, 1.725, 'Mức vận động')
    if activity not in (1.2, 1.375, 1.55, 1.725):
        raise IntakeError('Hãy chọn mức vận động có sẵn.')
    delta = measurement(body.get('goal_weight_change', 0), 0, 30, 'Số kg muốn thay đổi')
    if goal != 'maintain' and delta <= 0:
        raise IntakeError('Hãy nhập số kg muốn thay đổi lớn hơn 0.')
    return {
        'gender': gender,
        'age': measurement(body.get('age'), 10, 100, 'Tuổi', True),
        'height_cm': measurement(body.get('height_cm'), 100, 230, 'Chiều cao (cm)'),
        'weight_kg': measurement(body.get('weight_kg'), 25, 250, 'Cân nặng (kg)'),
        'activity': activity, 'goal_type': goal,
        'goal_weight_change': delta if goal != 'maintain' else 0,
        'meals_count': measurement(body.get('meals_count', 3), 2, 6, 'Số bữa', True),
        'preference': text(body.get('preference', ''), 400, 'Ghi chú'),
    }


METRICS = ('calories', 'protein_g', 'carbs_g', 'fat_g', 'fiber_g')


def normalize_item(item):
    if not isinstance(item, dict):
        raise IntakeError('Dữ liệu món ăn không hợp lệ.')
    name = text(item.get('name'), 150, 'Tên món')
    portion = text(item.get('portion'), 200, 'Khẩu phần')
    if not name or not portion:
        raise IntakeError('Món ăn cần tên và khẩu phần.')
    return {'name': name, 'portion': portion,
            **{key: number(item.get(key, 0) if key == 'fiber_g' else item.get(key)) for key in METRICS}}


def normalize_plan(raw, expected_meals=None):
    if not isinstance(raw, dict):
        raise IntakeError('Thực đơn không hợp lệ.')
    meals = raw.get('meals')
    if not isinstance(meals, list) or not 1 <= len(meals) <= 6 or (expected_meals and len(meals) != expected_meals):
        raise IntakeError('Số bữa AI trả về không khớp hồ sơ hoặc dữ liệu không hợp lệ.')
    cleaned = []
    for meal in meals:
        if not isinstance(meal, dict) or not isinstance(meal.get('items'), list) or not 1 <= len(meal['items']) <= 15:
            raise IntakeError('Mỗi bữa cần từ 1 đến 15 món.')
        items = [normalize_item(item) for item in meal['items']]
        label = text(meal.get('meal_type'), 50, 'Tên bữa')
        if not label:
            raise IntakeError('Thiếu tên bữa ăn.')
        cleaned.append({'meal_type': label, 'time_hint': text(meal.get('time_hint', ''), 50, 'Giờ ăn'),
                        'items': items, **{key: round(sum(i[key] for i in items), 1) for key in METRICS}})
    totals = {key: round(sum(m[key] for m in cleaned), 1) for key in METRICS}
    if totals['calories'] > 20000:
        raise IntakeError('Tổng thực đơn quá lớn. Hãy kiểm tra lại khẩu phần.')
    title = text(raw.get('plan_name', 'Thực đơn hôm nay'), 150, 'Tên thực đơn')
    return {'plan_name': title or 'Thực đơn hôm nay', 'target_calories': totals.pop('calories'),
            **totals, 'advice': text(raw.get('advice', ''), 1000, 'Ghi chú thực đơn'), 'meals': cleaned}


def plan_arguments(profile):
    """Keep the existing server calculation; changing nutrition policy is a separate task."""
    p = profile
    bmr = 10*p['weight_kg'] + 6.25*p['height_cm'] - 5*p['age'] + (5 if p['gender']=='male' else -161)
    tdee = bmr*p['activity']
    change = p['goal_weight_change']
    delta = min(600, max(250, round(change*100))) if change > 0 else 0
    delta = -delta if p['goal_type']=='lose' else delta if p['goal_type']=='gain' else 0
    target = round(max(1100, min(4500, tdee+delta)))
    goal = {'maintain':'Duy trì cân nặng', 'lose':'Giảm cân', 'gain':'Tăng cân'}[p['goal_type']]
    info = f'{"Nam" if p["gender"]=="male" else "Nữ"}, {p["age"]} tuổi, {p["height_cm"]:g} cm, {p["weight_kg"]:g} kg; BMR ước tính {bmr:.0f}, TDEE ước tính {tdee:.0f} kcal.'
    return goal, target, p['preference'], p['meals_count'], info
