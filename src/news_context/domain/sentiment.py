"""Sentiment value object for news articles."""

from enum import Enum


class Sentiment(Enum):
    """Sentiment classification for news articles.
    
    Business Rules:
    - POSITIVE: Article has positive sentiment (good news)
    - NEGATIVE: Article has negative sentiment (bad news)
    - NEUTRAL: Article has neutral sentiment (informational)
    
    Reference: openspec/specs/news-context/spec.md:2 (Sentiment Enum)
    """
    
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    
    def __str__(self) -> str:
        """Return the string value of the sentiment."""
        return self.value
    
    @classmethod
    def from_score(cls, score: float) -> "Sentiment":
        """Determine sentiment from a score.
        
        Args:
            score: Sentiment score between -1.0 and 1.0
            
        Returns:
            Sentiment enum value based on score:
            - score > 0.2: POSITIVE
            - score < -0.2: NEGATIVE
            - otherwise: NEUTRAL
            
        Example:
            >>> Sentiment.from_score(0.75)
            <Sentiment.POSITIVE: 'positive'>
            >>> Sentiment.from_score(-0.5)
            <Sentiment.NEGATIVE: 'negative'>
            >>> Sentiment.from_score(0.1)
            <Sentiment.NEUTRAL: 'neutral'>
        """
        if score > 0.2:
            return cls.POSITIVE
        elif score < -0.2:
            return cls.NEGATIVE
        else:
            return cls.NEUTRAL