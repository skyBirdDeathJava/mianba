import hashlib
import time
from collections import OrderedDict

class TTLCache:
    """LRU + TTL 缓存，用于缓存系统提示词"""
    def __init__(self, capacity: int = 32, default_ttl: int = 300):
        self._cache = OrderedDict()
        self._capacity = capacity
        self._default_ttl = default_ttl

    def get(self, key: str):
        if key not in self._cache:
            return None
        value, expiry = self._cache[key]
        if time.time() > expiry:
            del self._cache[key]
            return None
        self._cache.move_to_end(key)
        return value

    def set(self, key: str, value, ttl: int = None):
        expiry = time.time() + (ttl or self._default_ttl)
        self._cache[key] = (value, expiry)
        self._cache.move_to_end(key)
        if len(self._cache) > self._capacity:
            self._cache.popitem(last=False)

    def invalidate(self, key: str):
        self._cache.pop(key, None)

_system_prompt_cache = TTLCache(capacity=32, default_ttl=600)

CACHE_HIT_KEY = "__prompt_cache_hit__"

def get_cached_system_prompt(system_content: str) -> str:
    """缓存 system prompt 原文并返回，供 API 级前缀缓存使用"""
    content_hash = hashlib.md5(system_content.encode('utf-8')).hexdigest()
    _system_prompt_cache.set(content_hash, system_content)
    return system_content
