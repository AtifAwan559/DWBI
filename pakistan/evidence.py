"""Traceable review topic mentions, not verified faults or crash causes."""
import re

TOPICS = {
    'Braking': r'\b(?:brakes?|braking|abs)\b',
    'Tyres': r'\b(?:tyres?|tires?|blowouts?)\b',
    'Steering': r'\bsteering\b',
    'Engine': r'\b(?:engine|stalling|overheating)\b',
    'Safety equipment': r'\b(?:airbags?|seatbelts?|traction control)\b',
}


def extract(conn):
    conn.execute('DELETE FROM Review_Topic_Evidence')
    for key, text in conn.execute('SELECT review_key,review_text FROM Fact_Reviews WHERE review_text IS NOT NULL').fetchall():
        for topic, pattern in TOPICS.items():
            sentence = next((s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if re.search(pattern, s, re.I)), None)
            if sentence:
                conn.execute('INSERT INTO Review_Topic_Evidence VALUES (?,?,?,?)',
                             (key, topic, sentence, 'keyword-topic-v1; sentiment unknown; unverified owner claim'))
