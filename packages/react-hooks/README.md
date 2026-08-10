# @h1s97x/react-hooks

A collection of production-ready React hooks: debounce, async state, mobile detection, and API fetch.

## Features

- **`useDebounce`** — debounce any value
- **`useDebouncedSearch`** — debounced search input
- **`useDebouncedFilters`** — debounce only text fields, instant for dropdowns
- **`useDebouncedCallback`** — debounce a function call
- **`useAsyncState`** — generic async state (data / loading / error)
- **`useApiFetch`** — unified API fetch with dual-format parsing
- **`useIsMobile`** — CSS media-query mobile detection

## Install

```bash
pnpm add @h1s97x/react-hooks
# or
npm install @h1s97x/react-hooks
```

> Requires `react >= 18`.

## Hooks

### useDebounce

Debounces a changing value.

```tsx
import { useDebounce } from '@h1s97x/react-hooks'

function Search() {
  const [query, setQuery] = useState('')
  const debounced = useDebounce(query, 300)

  useEffect(() => {
    // triggered only after 300ms of no changes
    search(debounced)
  }, [debounced])

  return <input value={query} onChange={e => setQuery(e.target.value)} />
}
```

### useDebouncedSearch

Separates the immediate input value (for UI) from the debounced value (for API calls).

```tsx
import { useDebouncedSearch } from '@h1s97x/react-hooks'

function SearchBox() {
  const { searchTerm, debouncedSearch, setSearchTerm, clearSearch } =
    useDebouncedSearch('', 500)

  useEffect(() => {
    if (debouncedSearch) fetchResults(debouncedSearch)
  }, [debouncedSearch])

  return (
    <>
      <input value={searchTerm} onChange={e => setSearchTerm(e.target.value)} />
      <button onClick={clearSearch}>Clear</button>
    </>
  )
}
```

### useDebouncedFilters

Debounces only the specified text fields; dropdown/select changes take effect immediately.

```tsx
import { useDebouncedFilters } from '@h1s97x/react-hooks'

const DEBOUNCE_KEYS = ['keyword']  // must be stable

function Filters() {
  const { filters, debouncedFilters, setFilter, clearFilters } =
    useDebouncedFilters({ keyword: '', status: 'all' }, DEBOUNCE_KEYS)

  useEffect(() => {
    fetchList(debouncedFilters)
  }, [debouncedFilters])

  return (
    <>
      <input
        value={filters.keyword}
        onChange={e => setFilter('keyword', e.target.value)}
      />
      <select
        value={filters.status}
        onChange={e => setFilter('status', e.target.value)} // instant
      >
        <option value="all">All</option>
        <option value="active">Active</option>
      </select>
    </>
  )
}
```

> **Note:** `debounceKeys` must be stable — define it outside the component or wrap it in `useMemo`.

### useDebouncedCallback

Debounces a function call.

```tsx
import { useDebouncedCallback } from '@h1s97x/react-hooks'

function App() {
  const onSave = useDebouncedCallback(() => save(), 500)

  return <button onClick={onSave}>Save</button>
}
```

### useAsyncState

Generic async state management — eliminates repetitive `try/catch/setState` for API calls.

```tsx
import { useAsyncState } from '@h1s97x/react-hooks'

function UserList() {
  const { data, loading, error, execute, setData } = useAsyncState(fetchUsers)

  useEffect(() => {
    execute()
  }, [])

  if (loading) return <p>Loading…</p>
  if (error) return <p>Error: {error}</p>
  return <ul>{data?.map(u => <li key={u.id}>{u.name}</li>)}</ul>
}
```

### useApiFetch

Unified API fetch hook. Handles both `{ code: 200, data }` and `{ success: true, data }` formats, manages loading/error state, and sends `credentials: 'include'` by default.

```tsx
import { useApiFetch } from '@h1s97x/react-hooks'

function Profile() {
  const { data, error, loading, fetchApi } = useApiFetch<User>()

  useEffect(() => {
    fetchApi('/api/me')
  }, [])

  if (loading) return <p>Loading…</p>
  if (error) return <p>Error: {error}</p>
  return <p>Hello, {data?.name}</p>
}
```

### useIsMobile

Detects mobile viewports via CSS media query (`max-width: 767px`).

```tsx
import { useIsMobile } from '@h1s97x/react-hooks'

function Layout() {
  const isMobile = useIsMobile()
  return isMobile ? <MobileNav /> : <Sidebar />
}
```

## License

MIT
