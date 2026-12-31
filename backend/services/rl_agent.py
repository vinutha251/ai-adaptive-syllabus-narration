"""
Q-learning agent that decides the next quiz difficulty.
Uses LATEST quiz performance, not overall average.
"""

import json
import random

DIFFICULTIES = ["easy", "medium", "hard"]
ALPHA = 0.3      # learning rate
GAMMA = 0.9      # discount factor
EPSILON = 0.15   # 15% of the time, explore instead of exploit


def score_bucket(percentage):
    """Score buckets for state encoding."""
    if percentage < 40:
        return "low"
    elif percentage < 60:
        return "mid_low"
    elif percentage < 80:
        return "mid_high"
    else:
        return "high"


def encode_state(current_difficulty, latest_score, risk_label):
    """
    Encode state based on LATEST quiz score, not overall average.
    """
    return f"{current_difficulty}|{score_bucket(latest_score)}|{risk_label}"


class QLearningAgent:
    def __init__(self, qtable_json=None):
        self.q = json.loads(qtable_json) if qtable_json else {}

    def _ensure_state(self, state):
        if state not in self.q:
            self.q[state] = {a: 0.0 for a in DIFFICULTIES}

    def choose_action(self, state, latest_score=None):
        """
        Epsilon-greedy action selection.
        Takes into account latest score for better decisions.
        """
        self._ensure_state(state)
        
        # If score is very low, force easy (safety net)
        if latest_score is not None and latest_score < 40:
            return "easy"
        
        if random.random() < EPSILON:
            return random.choice(DIFFICULTIES)
        
        state_values = self.q[state]
        return max(state_values, key=state_values.get)

    def update(self, state, action, reward, next_state):
        """Q-learning update rule."""
        self._ensure_state(state)
        self._ensure_state(next_state)

        old_value = self.q[state][action]
        future_best = max(self.q[next_state].values())

        new_value = old_value + ALPHA * (reward + GAMMA * future_best - old_value)
        self.q[state][action] = round(new_value, 4)

    def to_json(self):
        return json.dumps(self.q)

    def decide_next_action(self, latest_score, current_difficulty, topic, previous_score=None):
        """
        Simple rule-based decision (used before Q-learning takes over).
        Based on LATEST score, not overall average.
        """
        # Calculate improvement if previous score exists
        improvement = None
        if previous_score is not None:
            improvement = latest_score - previous_score
        
        # Decision based on latest score
        if latest_score >= 80:
            # Mastered -> Advance
            if current_difficulty == "easy":
                recommended = "medium"
                action = "advance"
                reason = f"Student scored {latest_score}% - mastered beginner level. Moving to medium."
            elif current_difficulty == "medium":
                recommended = "hard"
                action = "advance"
                reason = f"Student scored {latest_score}% - mastered medium level. Moving to advanced."
            else:
                recommended = "hard"
                action = "master"
                reason = f"Student scored {latest_score}% - advanced level mastered. Ready for next topic."
        
        elif latest_score >= 60:
            # Moderate understanding -> Reinforce at same level
            recommended = current_difficulty
            action = "reinforce"
            reason = f"Student scored {latest_score}% - good understanding. Reinforcing at same level."
        
        else:
            # Below 60% -> Needs reinforcement at easier level
            if current_difficulty == "easy":
                recommended = "easy"
                action = "reinforce"
                reason = f"Student scored {latest_score}% - needs improvement. Reinforcing easy level."
            elif current_difficulty == "medium":
                recommended = "easy"
                action = "reinforce"
                reason = f"Student scored {latest_score}% - struggling with medium. Moving to easy for reinforcement."
            else:
                recommended = "medium"
                action = "reinforce"
                reason = f"Student scored {latest_score}% - struggling with advanced. Moving to medium for reinforcement."

        return {
            "current_topic": topic,
            "quiz_score": latest_score,
            "current_difficulty": current_difficulty,
            "recommended_difficulty": recommended,
            "action": action,
            "reason": reason,
            "improvement": improvement
        }


def compute_reward(next_difficulty, latest_score, risk_label, previous_score=None):
    """
    Compute reward based on LATEST performance.
    Rewards improvement and appropriate difficulty matching.
    """
    reward = 0.0

    # Base reward based on score
    if latest_score >= 80:
        reward += 2.0  # High score = good
    elif latest_score >= 60:
        reward += 1.0  # Moderate score
    elif latest_score >= 40:
        reward += 0.0  # Below average
    else:
        reward -= 1.0  # Very low score = bad

    # Bonus for improvement
    if previous_score is not None:
        improvement = latest_score - previous_score
        if improvement > 20:
            reward += 1.5  # Big improvement
        elif improvement > 10:
            reward += 0.8  # Some improvement
        elif improvement > 0:
            reward += 0.3  # Small improvement
        elif improvement < -20:
            reward -= 1.0  # Big drop

    # Difficulty appropriateness
    if latest_score >= 80 and next_difficulty in ["medium", "hard"]:
        reward += 1.0  # Challenged appropriately
    elif latest_score >= 60 and next_difficulty == current_difficulty:
        reward += 0.5  # Right difficulty
    elif latest_score < 40 and next_difficulty == "hard":
        reward -= 1.5  # Too hard for struggling student
    elif latest_score < 40 and next_difficulty == "easy":
        reward += 1.0  # Good call to reduce difficulty

    return round(reward, 2)


def get_recommendation(latest_score, current_difficulty, topic, previous_score=None, risk_label="low"):
    """
    Main function to get adaptive recommendation.
    """
    # Create a temporary agent
    agent = QLearningAgent()
    
    # Encode state
    state = encode_state(current_difficulty, latest_score, risk_label)
    
    # Get action
    action = agent.choose_action(state, latest_score)
    
    # Get decision
    decision = agent.decide_next_action(latest_score, current_difficulty, topic, previous_score)
    
    return decision