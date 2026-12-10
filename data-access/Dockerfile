# Stage 1 : Build & Publish
FROM mcr.microsoft.com/dotnet/sdk:8.0-alpine AS build
WORKDIR /src

COPY src/DataAccess.Api/DataAccess.Api.csproj src/DataAccess.Api/
RUN dotnet restore src/DataAccess.Api/DataAccess.Api.csproj

COPY src/DataAccess.Api/ src/DataAccess.Api/
RUN dotnet publish src/DataAccess.Api/DataAccess.Api.csproj -c Release -o /app/publish --no-restore

# Stage 2 : Runtime léger
FROM mcr.microsoft.com/dotnet/aspnet:8.0-alpine AS runtime
WORKDIR /app

# Utilisateur non-root pour la sécurité du conteneur
RUN adduser -D -H appuser
USER appuser

COPY --from=build /app/publish .

ENV ASPNETCORE_URLS=http://+:5000
EXPOSE 5000

ENTRYPOINT ["dotnet", "DataAccess.Api.dll"]
