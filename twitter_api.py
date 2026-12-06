"""X (Twitter) API v2 ile tek tweet ve thread gönderimi."""

import os
from typing import List

import tweepy

import config  # noqa: F401  (.env'i yükler)


class TwitterAPI:
    def __init__(self):
        keys = [os.getenv(k) for k in (
            "TWITTER_API_KEY", "TWITTER_API_SECRET",
            "TWITTER_ACCESS_TOKEN", "TWITTER_ACCESS_TOKEN_SECRET")]
        if not all(keys):
            raise RuntimeError("Twitter API anahtarları eksik (.env)")
        self.client = tweepy.Client(
            consumer_key=keys[0], consumer_secret=keys[1],
            access_token=keys[2], access_token_secret=keys[3],
        )

    @staticmethod
    def url(tweet_id: str) -> str:
        return f"https://x.com/{config.X_USERNAME}/status/{tweet_id}"

    def post_thread(self, tweets: List[str]) -> dict:
        """Tweetleri sırayla birbirine yanıt olarak gönderir (tek tweet de olur).

        Dönüş: {'success': bool, 'tweet_ids': [...], 'url': ilk tweet, 'error': str}
        Thread yarıda kesilirse gönderilenlerin id'leri yine döner.
        """
        ids: List[str] = []
        try:
            for text in tweets:
                resp = self.client.create_tweet(
                    text=text, in_reply_to_tweet_id=ids[-1] if ids else None)
                ids.append(str(resp.data["id"]))
        except tweepy.TweepyException as e:
            return {"success": False, "tweet_ids": ids,
                    "url": self.url(ids[0]) if ids else None, "error": str(e)}
        return {"success": True, "tweet_ids": ids, "url": self.url(ids[0]), "error": None}

    def test_connection(self) -> str:
        me = self.client.get_me()
        return me.data.username


if __name__ == "__main__":
    print(f"✅ Bağlantı başarılı: @{TwitterAPI().test_connection()}")
