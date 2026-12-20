## Architecture Diagram

```mermaid
flowchart LR
    U[User / Browser] --> UI[React + Vite UI]
    UI -->|REST API| API[FastAPI Backend]
    API --> M[Map / Guide Endpoints]
    API --> DB[(Data / Storage)]
```

## Trip Planning Flow

```mermaid
flowchart TD
    A[Open Pace] --> B[Enter Destination & Preferences]
    B --> C[FastAPI Processes Request]
    C --> D[Fetch Route / Guide Data]
    D --> E[Render Map & Itinerary in UI]
```
