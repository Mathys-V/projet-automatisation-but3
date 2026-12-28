using DataAccess.Api.Services;
using Microsoft.Extensions.Caching.Memory;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "Data Access API (QR / EAN13)", Version = "v1" });
});

builder.Services.AddMemoryCache();

var ttlSeconds = int.TryParse(Environment.GetEnvironmentVariable("CACHE_TTL_SECONDS"), out var ttl) ? ttl : 300;
builder.Services.AddSingleton(sp => new ProductCacheService(sp.GetRequiredService<IMemoryCache>(), ttlSeconds));

var connStr = builder.Configuration.GetConnectionString("DefaultConnection")
    ?? Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection")
    ?? throw new InvalidOperationException("ConnectionStrings__DefaultConnection non configurée.");

builder.Services.AddSingleton<IProductRepository>(_ => new PostgresProductRepository(connStr));

var app = builder.Build();

// Swagger activé pour évaluation Jalon J2 (accessible en dev sur :5000/swagger)
app.UseSwagger();
app.UseSwaggerUI();

app.MapControllers();

app.Run();
