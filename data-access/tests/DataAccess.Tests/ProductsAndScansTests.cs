using DataAccess.Api.Controllers;
using DataAccess.Api.Models;
using DataAccess.Api.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Caching.Memory;
using Xunit;

namespace DataAccess.Tests;

internal sealed class FakeProductRepository : IProductRepository
{
    public readonly Dictionary<string, ProductDto> Products = new();
    public readonly List<ScanRecordDto> Scans = new();
    public int GetByCodeCalls { get; private set; }
    private int _nextId = 1;

    public FakeProductRepository()
    {
        Products["3017620422003"] = new ProductDto(
            1, "3017620422003", "EAN13", "Nutella 400g", "Pâte à tartiner", 3.49m, 42,
            DateTime.UtcNow, DateTime.UtcNow);
        _nextId = 2;
    }

    public Task<bool> PingAsync(CancellationToken ct = default) => Task.FromResult(true);

    public Task<ProductDto?> GetByCodeAsync(string code, CancellationToken ct = default)
    {
        GetByCodeCalls++;
        Products.TryGetValue(code, out var p);
        return Task.FromResult(p);
    }

    public Task<IReadOnlyList<ProductDto>> GetAllAsync(CancellationToken ct = default)
        => Task.FromResult<IReadOnlyList<ProductDto>>(Products.Values.ToList());

    public Task<ProductDto> CreateAsync(CreateProductRequest req, CancellationToken ct = default)
    {
        var dto = new ProductDto(_nextId++, req.Code, req.TypeCode, req.Nom, req.Description, req.Prix, req.Stock, DateTime.UtcNow, DateTime.UtcNow);
        Products[req.Code] = dto;
        return Task.FromResult(dto);
    }

    public Task<ProductDto?> UpdateByCodeAsync(string code, UpdateProductRequest req, CancellationToken ct = default)
    {
        if (!Products.TryGetValue(code, out var existing))
            return Task.FromResult<ProductDto?>(null);

        var updated = existing with { Nom = req.Nom, Description = req.Description, Prix = req.Prix, Stock = req.Stock, UpdatedAt = DateTime.UtcNow };
        Products[code] = updated;
        return Task.FromResult<ProductDto?>(updated);
    }

    public Task<ScanRecordDto> AddScanAsync(CreateScanRequest req, CancellationToken ct = default)
    {
        var record = new ScanRecordDto(Scans.Count + 1, req.CodeLu, req.TypeCode, req.Statut, req.Source, req.ProduitId, DateTime.UtcNow);
        Scans.Add(record);
        return Task.FromResult(record);
    }

    public Task<IReadOnlyList<ScanRecordDto>> GetRecentScansAsync(int limit = 50, CancellationToken ct = default)
        => Task.FromResult<IReadOnlyList<ScanRecordDto>>(Scans.Take(limit).ToList());
}

public sealed class ProductsAndScansTests
{
    private static (ProductsController prodCtrl, ScansController scanCtrl, FakeProductRepository repo) BuildControllers()
    {
        var repo = new FakeProductRepository();
        var cache = new ProductCacheService(new MemoryCache(new MemoryCacheOptions()), 300);
        return (new ProductsController(repo, cache), new ScansController(repo), repo);
    }

    [Fact]
    public async Task GetByCode_UsesCacheOnSecondCall()
    {
        var (ctrl, _, repo) = BuildControllers();

        var r1 = await ctrl.GetByCode("3017620422003", CancellationToken.None);
        var ok1 = Assert.IsType<OkObjectResult>(r1.Result);
        var body1 = Assert.IsType<ProductLookupResponse>(ok1.Value);
        Assert.False(body1.CacheHit);
        Assert.Equal(1, repo.GetByCodeCalls);

        var r2 = await ctrl.GetByCode("3017620422003", CancellationToken.None);
        var ok2 = Assert.IsType<OkObjectResult>(r2.Result);
        var body2 = Assert.IsType<ProductLookupResponse>(ok2.Value);
        Assert.True(body2.CacheHit);
        Assert.Equal(1, repo.GetByCodeCalls); // Pas de nouvel appel BDD
    }

    [Fact]
    public async Task GetByCode_NotFoundIsNeverCached()
    {
        var (ctrl, _, repo) = BuildControllers();

        var r1 = await ctrl.GetByCode("9999999999999", CancellationToken.None);
        Assert.IsType<NotFoundObjectResult>(r1.Result);

        var r2 = await ctrl.GetByCode("9999999999999", CancellationToken.None);
        Assert.IsType<NotFoundObjectResult>(r2.Result);

        Assert.Equal(2, repo.GetByCodeCalls);
    }

    [Fact]
    public async Task UpdateProduct_InvalidatesCache()
    {
        var (ctrl, _, repo) = BuildControllers();

        await ctrl.GetByCode("3017620422003", CancellationToken.None); // Met en cache (1 appel)
        var upd = await ctrl.Update("3017620422003", new UpdateProductRequest("Nutella 750g", "Grand pot", 5.20m, 10), CancellationToken.None);
        Assert.IsType<OkObjectResult>(upd.Result);

        var rAfter = await ctrl.GetByCode("3017620422003", CancellationToken.None);
        var okAfter = Assert.IsType<OkObjectResult>(rAfter.Result);
        var bodyAfter = Assert.IsType<ProductLookupResponse>(okAfter.Value);

        Assert.False(bodyAfter.CacheHit); // Cache invalidé donc MISS
        Assert.Equal("Nutella 750g", bodyAfter.Product.Nom);
        Assert.Equal(2, repo.GetByCodeCalls);
    }

    [Fact]
    public async Task CreateProduct_WriteThroughCache()
    {
        var (ctrl, _, repo) = BuildControllers();

        var created = await ctrl.Create(new CreateProductRequest("https://iut-amiens.fr/test", "QR", "Badge Test", null, 0m, 5), CancellationToken.None);
        Assert.IsType<CreatedAtActionResult>(created.Result);

        var lookup = await ctrl.GetByCode(Uri.EscapeDataString("https://iut-amiens.fr/test"), CancellationToken.None);
        var ok = Assert.IsType<OkObjectResult>(lookup.Result);
        var body = Assert.IsType<ProductLookupResponse>(ok.Value);

        Assert.True(body.CacheHit); // Déjà en cache via POST
        Assert.Equal(0, repo.GetByCodeCalls);
    }

    [Fact]
    public async Task CreateScan_ValidAndInvalidPayloads()
    {
        var (_, scanCtrl, _) = BuildControllers();

        var okRes = await scanCtrl.Create(new CreateScanRequest("3017620422003", "EAN13", "FOUND", "IMAGE", 1), CancellationToken.None);
        var created = Assert.IsType<ObjectResult>(okRes.Result);
        Assert.Equal(201, created.StatusCode);

        var badRes = await scanCtrl.Create(new CreateScanRequest("123", "BARCODE_INVALID", "FOUND", "IMAGE", null), CancellationToken.None);
        Assert.IsType<BadRequestObjectResult>(badRes.Result);
    }
}
