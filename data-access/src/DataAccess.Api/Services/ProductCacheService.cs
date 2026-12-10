using DataAccess.Api.Models;
using Microsoft.Extensions.Caching.Memory;

namespace DataAccess.Api.Services;

/// <summary>
/// Gère le cache mémoire IMemoryCache (D1) :
/// - Clé : product:{code}
/// - TTL configurable (défaut 300s) + sliding 120s
/// - Write-through sur POST /api/products
/// - Invalidation explicite sur PUT /api/products/{code}
/// - Ne met jamais null en cache (404)
/// </summary>
public sealed class ProductCacheService
{
    private readonly IMemoryCache _cache;
    private readonly TimeSpan _ttl;

    public ProductCacheService(IMemoryCache cache, int ttlSeconds = 300)
    {
        _cache = cache;
        _ttl = TimeSpan.FromSeconds(Math.Max(1, ttlSeconds));
    }

    private static string BuildKey(string code) => $"product:{code}";

    public bool TryGet(string code, out ProductDto? product)
    {
        return _cache.TryGetValue(BuildKey(code), out product) && product is not null;
    }

    public void Set(ProductDto product)
    {
        var options = new MemoryCacheEntryOptions
        {
            AbsoluteExpirationRelativeToNow = _ttl,
            SlidingExpiration = TimeSpan.FromSeconds(Math.Min(120, _ttl.TotalSeconds))
        };
        _cache.Set(BuildKey(product.Code), product, options);
    }

    public void Invalidate(string code)
    {
        _cache.Remove(BuildKey(code));
    }
}
