-- Base de la plateforme : extension pgvector (recherche sémantique, bloc 1c).
CREATE EXTENSION IF NOT EXISTS vector;
-- Base de Langfuse (profil `langfuse`), sur le même serveur : une seule base à opérer.
CREATE DATABASE langfuse;
