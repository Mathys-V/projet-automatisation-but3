using DataAccess.Api.Models;
using Npgsql;

namespace DataAccess.Api.Services;

public sealed class PostgresProductRepository : IProductRepository
{
    private readonly string _connectionString;

    public PostgresProductRepository(string connectionString)
    {
        _connectionString = connectionString;
    }

    public async Task<bool> PingAsync(CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand("SELECT 1", conn);
        await cmd.ExecuteScalarAsync(ct);
        return true;
    }

    public async Task<ProductDto?> GetByCodeAsync(string code, CancellationToken ct = default)
    {
        const string sql = """
            SELECT id, code, type_code, nom, description, prix, stock, created_at, updated_at
            FROM produit
            WHERE code = @code
            LIMIT 1;
            """;

        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("code", code);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        return await reader.ReadAsync(ct) ? MapProduct(reader) : null;
    }

    public async Task<IReadOnlyList<ProductDto>> GetAllAsync(CancellationToken ct = default)
    {
        const string sql = """
            SELECT id, code, type_code, nom, description, prix, stock, created_at, updated_at
            FROM produit
            ORDER BY id ASC;
            """;

        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand(sql, conn);
        await using var reader = await cmd.ExecuteReaderAsync(ct);

        var items = new List<ProductDto>();
        while (await reader.ReadAsync(ct))
        {
            items.Add(MapProduct(reader));
        }
        return items;
    }

    public async Task<ProductDto> CreateAsync(CreateProductRequest req, CancellationToken ct = default)
    {
        const string sql = """
            INSERT INTO produit (code, type_code, nom, description, prix, stock)
            VALUES (@code, @type_code, @nom, @description, @prix, @stock)
            RETURNING id, code, type_code, nom, description, prix, stock, created_at, updated_at;
            """;

        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("code", req.Code);
        cmd.Parameters.AddWithValue("type_code", req.TypeCode);
        cmd.Parameters.AddWithValue("nom", req.Nom);
        cmd.Parameters.AddWithValue("description", (object?)req.Description ?? DBNull.Value);
        cmd.Parameters.AddWithValue("prix", req.Prix);
        cmd.Parameters.AddWithValue("stock", req.Stock);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        await reader.ReadAsync(ct);
        return MapProduct(reader);
    }

    public async Task<ProductDto?> UpdateByCodeAsync(string code, UpdateProductRequest req, CancellationToken ct = default)
    {
        const string sql = """
            UPDATE produit
            SET nom = @nom,
                description = @description,
                prix = @prix,
                stock = @stock,
                updated_at = NOW()
            WHERE code = @code
            RETURNING id, code, type_code, nom, description, prix, stock, created_at, updated_at;
            """;

        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("code", code);
        cmd.Parameters.AddWithValue("nom", req.Nom);
        cmd.Parameters.AddWithValue("description", (object?)req.Description ?? DBNull.Value);
        cmd.Parameters.AddWithValue("prix", req.Prix);
        cmd.Parameters.AddWithValue("stock", req.Stock);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        return await reader.ReadAsync(ct) ? MapProduct(reader) : null;
    }

    public async Task<ScanRecordDto> AddScanAsync(CreateScanRequest req, CancellationToken ct = default)
    {
        const string sql = """
            INSERT INTO scan_historique (code_lu, type_code, statut, source, produit_id)
            VALUES (@code_lu, @type_code, @statut, @source, @produit_id)
            RETURNING id, code_lu, type_code, statut, source, produit_id, scanned_at;
            """;

        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("code_lu", req.CodeLu);
        cmd.Parameters.AddWithValue("type_code", req.TypeCode);
        cmd.Parameters.AddWithValue("statut", req.Statut);
        cmd.Parameters.AddWithValue("source", req.Source);
        cmd.Parameters.AddWithValue("produit_id", (object?)req.ProduitId ?? DBNull.Value);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        await reader.ReadAsync(ct);
        return new ScanRecordDto(
            reader.GetInt32(0),
            reader.GetString(1),
            reader.GetString(2),
            reader.GetString(3),
            reader.GetString(4),
            reader.IsDBNull(5) ? null : reader.GetInt32(5),
            reader.GetDateTime(6)
        );
    }

    public async Task<IReadOnlyList<ScanRecordDto>> GetRecentScansAsync(int limit = 50, CancellationToken ct = default)
    {
        const string sql = """
            SELECT id, code_lu, type_code, statut, source, produit_id, scanned_at
            FROM scan_historique
            ORDER BY scanned_at DESC
            LIMIT @limit;
            """;

        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("limit", Math.Clamp(limit, 1, 200));

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var items = new List<ScanRecordDto>();
        while (await reader.ReadAsync(ct))
        {
            items.Add(new ScanRecordDto(
                reader.GetInt32(0),
                reader.GetString(1),
                reader.GetString(2),
                reader.GetString(3),
                reader.GetString(4),
                reader.IsDBNull(5) ? null : reader.GetInt32(5),
                reader.GetDateTime(6)
            ));
        }
        return items;
    }

    private static ProductDto MapProduct(NpgsqlDataReader reader) => new(
        reader.GetInt32(0),
        reader.GetString(1),
        reader.GetString(2),
        reader.GetString(3),
        reader.IsDBNull(4) ? null : reader.GetString(4),
        reader.GetDecimal(5),
        reader.GetInt32(6),
        reader.GetDateTime(7),
        reader.GetDateTime(8)
    );
}
