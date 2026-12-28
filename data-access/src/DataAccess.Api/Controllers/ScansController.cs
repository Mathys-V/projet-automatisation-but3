using DataAccess.Api.Models;
using DataAccess.Api.Services;
using Microsoft.AspNetCore.Mvc;

namespace DataAccess.Api.Controllers;

[ApiController]
[Route("api/scans")]
public sealed class ScansController : ControllerBase
{
    private static readonly HashSet<string> ValidTypes = new(StringComparer.OrdinalIgnoreCase) { "QR", "EAN13" };
    private static readonly HashSet<string> ValidStatuses = new(StringComparer.OrdinalIgnoreCase) { "FOUND", "NOT_FOUND", "INVALID" };
    private static readonly HashSet<string> ValidSources = new(StringComparer.OrdinalIgnoreCase) { "IMAGE", "MANUAL" };

    private readonly IProductRepository _repo;

    public ScansController(IProductRepository repo)
    {
        _repo = repo;
    }

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<ScanRecordDto>>> GetRecent([FromQuery] int limit = 50, CancellationToken ct = default)
    {
        var scans = await _repo.GetRecentScansAsync(limit, ct);
        return Ok(scans);
    }

    [HttpPost]
    public async Task<ActionResult<ScanRecordDto>> Create([FromBody] CreateScanRequest req, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(req.CodeLu)
            || !ValidTypes.Contains(req.TypeCode)
            || !ValidStatuses.Contains(req.Statut)
            || !ValidSources.Contains(req.Source))
        {
            return BadRequest(new { error = "Paramètres de scan invalides." });
        }

        var normalized = req with
        {
            CodeLu = req.CodeLu.Trim(),
            TypeCode = req.TypeCode.ToUpperInvariant(),
            Statut = req.Statut.ToUpperInvariant(),
            Source = req.Source.ToUpperInvariant()
        };

        var record = await _repo.AddScanAsync(normalized, ct);
        return StatusCode(201, record);
    }
}
