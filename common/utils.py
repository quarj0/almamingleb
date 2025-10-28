from django.core.cache import cache


class CacheManager:
    @staticmethod
    def get_cache_key(prefix, identifier):
        return f"{prefix}:{identifier}"

    @staticmethod
    def set_cache(key, data, timeout=300):
        """Store data in cache"""
        try:
            cache.set(key, data, timeout=timeout)
            return True
        except Exception as e:
            print(f"Cache set error: {e}")
            return False

    @staticmethod
    def get_cache(key):
        """Retrieve data from cache"""
        try:
            return cache.get(key)
        except Exception as e:
            print(f"Cache get error: {e}")
            return None

    @staticmethod
    def delete_cache(key):
        """Delete single cache key"""
        try:
            cache.delete(key)
            return True
        except Exception as e:
            print(f"Cache delete error: {e}")
            return False

    @staticmethod
    def delete_pattern(pattern):
        """Delete multiple keys (requires Redis backend)"""
        try:
            cache.delete_pattern(pattern)
            return True
        except Exception as e:
            print(f"Cache pattern delete error: {e}")
            return False

    @staticmethod
    def invalidate_cache(prefix, identifier=None, obj_id=None):
        """
        Invalidate cache for a model or a global key.
        - If only prefix is provided, deletes that global key.
        - If identifier is provided, deletes user-specific keys.
        - If obj_id is also provided, deletes object-specific keys.
        """
        try:
            if identifier and obj_id:
                cache_key = f"{prefix}:{identifier}:{obj_id}"
                cache.delete(cache_key)
            elif identifier:
                cache_key = f"{prefix}:{identifier}"
                cache.delete(cache_key)
            else:
                cache.delete(prefix)
            return True
        except Exception as e:
            print(f"Cache invalidate error: {e}")
            return False
