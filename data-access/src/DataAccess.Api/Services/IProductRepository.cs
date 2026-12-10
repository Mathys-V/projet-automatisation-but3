using DataAccess.Api.Models;

namespace DataAccess.Api.Services;

public interface IProductRepository
{
    Task<bool> PingAsync(CancellationToken ct = default);
    Task<ProductDto?> GetByCodeAsync(string code, CancellationToken ct = default);
    Task<IReadOnlyList<ProductDto>> GetAllAsync(CancellationToken ct = default);
    Task<ProductDto> CreateAsync(CreateProductRequest req, CancellationToken ct = default);
    Task<ProductDto?> UpdateByCodeAsync(string code, UpdateProductRequest req, CancellationToken ct = default);
    Task<ScanRecordDto> AddScanAsync(CreateScanRequest req, CancellationToken ct = default);
    Task<IReadOnlyList<ScanRecordDto>> GetRecentScansAsync(int limit = 50, CancellationToken ct = default);
}
