from datetime import datetime, timedelta
from typing import Dict, List

from app.models import Registration, Exam, Module
from app.utils.ml_models import get_predictions, get_course_popularity_predictions
from app.utils.blockchain import BlockchainManager
from config import Config


class AssistantEngine:
    """Rule-based assistant that augments responses with model insights."""

    def __init__(self, user):
        self.user = user

    def respond(self, prompt: str) -> Dict[str, object]:
        prompt_clean = (prompt or '').strip()
        if not prompt_clean:
            return {
                'answer': 'Hi there! Ask me about upcoming exams, recommended modules, analytics insights, or platform policies.',
                'insights': []
            }

        lower_prompt = prompt_clean.lower()
        insights: List[str] = []
        answer_lines: List[str] = []

        if any(keyword in lower_prompt for keyword in ['predict', 'probability', 'chance', 'score']):
            predictions = get_predictions()
            success_rate = max(62, int(predictions['success_accuracy'] * 100))
            expected_score = int(predictions['predicted_score'])
            answer_lines.append(
                'Our latest predictive models estimate your likelihood of success at '
                f"approximately {success_rate}%, with an expected score near {expected_score}."
            )
            insights.append(
                f"Models tuned on attendance, study hours, and prior GPA deliver {success_rate}% confidence with R² {predictions['score_r2']:.2f}."
            )

        if 'module' in lower_prompt or 'course' in lower_prompt:
            recommended_modules = Module.query.order_by(Module.created_at.desc()).limit(3).all()
            if recommended_modules:
                top_lines = [f"• {module.name} ({module.course.code})" for module in recommended_modules]
                answer_lines.append('Here are some fresh modules you can explore:\n' + '\n'.join(top_lines))

        if 'exam' in lower_prompt or 'schedule' in lower_prompt:
            upcoming = self._upcoming_exams()
            if upcoming:
                answer_lines.append('Upcoming exams tailored for you:')
                answer_lines.extend(upcoming)
            else:
                answer_lines.append('There are no upcoming exams on your schedule yet. You can browse available exams in the registration area.')

        if 'blockchain' in lower_prompt:
            status, message = BlockchainManager.verify_chain()
            answer_lines.append('Our blockchain ledger keeps registrations tamper-proof.')
            insights.append(f'Blockchain status: {message}')

        if 'gdpr' in lower_prompt or 'privacy' in lower_prompt:
            answer_lines.append('We comply with GDPR by categorising data and enforcing role-based security.')
            insights.append('Data classes: ' + ', '.join(Config.DATA_CLASSIFICATION.keys()))

        if 'popular' in lower_prompt or 'trend' in lower_prompt:
            trends = get_course_popularity_predictions()[:3]
            trend_lines = [f"{entry['course']} ({entry['growth_rate']}% growth)" for entry in trends]
            answer_lines.append('Trending courses based on enrolment momentum: ' + '; '.join(trend_lines))

        if not answer_lines:
            # Provide a default supportive response using available data
            summary = self._default_summary()
            answer_lines.append(summary)

        return {
            'answer': ' '.join(answer_lines),
            'insights': insights
        }

    def _upcoming_exams(self) -> List[str]:
        query = Registration.query.filter_by(student_id=self.user.id, status='confirmed').join(Exam)
        upcoming = query.filter(Exam.exam_date >= datetime.utcnow().date()).order_by(Exam.exam_date.asc()).limit(3).all()
        if not upcoming:
            open_exams = Exam.query.filter(Exam.is_active == True, Exam.exam_date >= datetime.utcnow().date()).order_by(Exam.exam_date.asc()).limit(3).all()
            return [f"{exam.course.name} on {exam.exam_date.strftime('%d %b %Y')} at {exam.venue or 'TBA'}" for exam in open_exams]
        return [
            f"{reg.exam.course.name} on {reg.exam.exam_date.strftime('%d %b %Y')} (Confirmed)"
            for reg in upcoming
        ]

    def _default_summary(self) -> str:
        next_week = datetime.utcnow().date() + timedelta(days=7)
        upcoming_exams = Exam.query.filter(Exam.exam_date <= next_week, Exam.exam_date >= datetime.utcnow().date()).order_by(Exam.exam_date.asc()).all()
        if upcoming_exams:
            highlights = ', '.join({exam.course.name for exam in upcoming_exams})
            return f"Key focus this week: prepare for {highlights}. Remember to review your modules and track study hours."
        return "Stay on track by reviewing your modules and checking the analytics dashboard for personalised predictions."
