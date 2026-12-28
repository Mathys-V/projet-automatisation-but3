using DataAccess.Api.Services;
using Microsoft.AspNetCore.Mvc;

namespace DataAccess.Api.Controllers;

[ApiController]
[Route("health")]
public sealed class HealthController : ControllerBase
{
    private readonly IProductRepository _repo;

    public HealthController(IProductRepository repo)
    {
        _repo = repo;
    }

    [HttpGet]
    public async Task<IActionResult> Get(CancellationToken ct)
    {
        try
        {
            await _repo.PingAsync(ct);
            return Ok(new { status = "ok", db = "connected" });
        }
        catch (Exception ex)
        {
            return StatusCode(503, new { status = "error", db = "disconnected", detail = ex.Message });
        }
    }
}
