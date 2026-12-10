namespace DataAccess.Api.Models;

public record ProductDto(
    int Id,
    string Code,
    string TypeCode,
    string Nom,
    string? Description,
    decimal Prix,
    int Stock,
    DateTime CreatedAt,
    DateTime UpdatedAt
);

public record CreateProductRequest(
    string Code,
    string TypeCode,
    string Nom,
    string? Description,
    decimal Prix,
    int Stock
);

public record UpdateProductRequest(
    string Nom,
    string? Description,
    decimal Prix,
    int Stock
);

public record ProductLookupResponse(
    bool CacheHit,
    ProductDto Product
);

public record CreateScanRequest(
    string CodeLu,
    string TypeCode,
    string Statut,
    string Source,
    int? ProduitId
);

public record ScanRecordDto(
    int Id,
    string CodeLu,
    string TypeCode,
    string Statut,
    string Source,
    int? ProduitId,
    DateTime ScannedAt
);
