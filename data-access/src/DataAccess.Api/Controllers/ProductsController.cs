using DataAccess.Api.Models;
using DataAccess.Api.Services;
using Microsoft.AspNetCore.Mvc;
using Npgsql;

namespace DataAccess.Api.Controllers;

[ApiController]
[Route("api/products")]
public sealed class ProductsController : ControllerBase
{
    private static readonly HashSet<string> ValidTypes = new(StringComparer.OrdinalIgnoreCase) { "QR", "EAN13" };
    private readonly IProductRepository _repo;
    private readonly ProductCacheService _cache;

    public ProductsController(IProductRepository repo, ProductCacheService cache)
    {
        _repo = repo;
        _cache = cache;
    }

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<ProductDto>>> GetAll(CancellationToken ct)
    {
        var list = await _repo.GetAllAsync(ct);
        return Ok(list);
    }

    [HttpGet("{*code}")]
    public async Task<ActionResult<ProductLookupResponse>> GetByCode(string code, CancellationToken ct)
    {
        var decoded = Uri.UnescapeDataString(code).Trim();
        if (string.IsNullOrWhiteSpace(decoded))
            return BadRequest(new { error = "Code produit manquant." });

        if (_cache.TryGet(decoded, out var cached) && cached is not null)
        {
            return Ok(new ProductLookupResponse(true, cached));
        }

        var product = await _repo.GetByCodeAsync(decoded, ct);
        if (product is null)
        {
            return NotFound(new { error = $"Produit '{decoded}' introuvable." });
        }

        _cache.Set(product);
        return Ok(new ProductLookupResponse(false, product));
    }

    [HttpPost]
    public async Task<ActionResult<ProductDto>> Create([FromBody] CreateProductRequest req, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(req.Code) || string.IsNullOrWhiteSpace(req.Nom) || !ValidTypes.Contains(req.TypeCode))
        {
            return BadRequest(new { error = "Paramètres produit invalides (code, nom et type_code QR|EAN13 requis)." });
        }

        var normalized = req with { Code = req.Code.Trim(), TypeCode = req.TypeCode.ToUpperInvariant() };

        try
        {
            var created = await _repo.CreateAsync(normalized, ct);
            _cache.Set(created); // Write-through en cache à la création
            return CreatedAtAction(nameof(GetByCode), new { code = created.Code }, created);
        }
        catch (PostgresException ex) when (ex.SqlState == PostgresErrorCodes.UniqueViolation)
        {
            return Conflict(new { error = $"Le code '{normalized.Code}' existe déjà." });
        }
    }

    [HttpPut("{*code}")]
    public async Task<ActionResult<ProductDto>> Update(string code, [FromBody] UpdateProductRequest req, CancellationToken ct)
    {
        var decoded = Uri.UnescapeDataString(code).Trim();
        if (string.IsNullOrWhiteSpace(decoded) || string.IsNullOrWhiteSpace(req.Nom))
        {
            return BadRequest(new { error = "Code et nom requis." });
        }

        var updated = await _repo.UpdateByCodeAsync(decoded, req, ct);
        if (updated is null)
        {
            return NotFound(new { error = $"Produit '{decoded}' introuvable." });
        }

        _cache.Invalidate(decoded); // Invalidation explicite immédiate (A6)
        return Ok(updated);
    }
}
