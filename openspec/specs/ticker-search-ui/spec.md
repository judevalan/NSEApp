# ticker-search-ui Specification

## Purpose
Defines the frontend ticker search experience: a deep-linkable results page whose state
lives entirely in the URL, a debounced, keyboard-navigable WAI-ARIA combobox typeahead,
server-driven sector filtering/sorting/pagination, browse-by-sector discovery on the
landing page, explicit loading/empty/error states, and remembered recent searches.

## Requirements

### Requirement: Dedicated, deep-linkable search results page

The frontend SHALL provide a dedicated search results page at `/search`. The page MUST
treat the URL query string as the source of truth for the query, sector filter, sort
order, and page number, so that a search can be shared, bookmarked, and revisited, and
browser back/forward navigation restores prior searches. Mutating any control MUST update
the URL.

#### Scenario: Results page renders from URL parameters

- **WHEN** a user opens `/search?q=bank&sector=Finance&sort=ticker&page=2`
- **THEN** the results reflect the query `bank`, are filtered to the `Finance` sector, sorted by ticker, and show page 2
- **THEN** the active filters are visibly reflected in the UI controls

#### Scenario: Changing a filter updates the URL

- **WHEN** the user selects a sector filter on the results page
- **THEN** the URL query string is updated to include the selected sector
- **THEN** the results reload without a full page reload

#### Scenario: Shared or revisited search restores state

- **WHEN** a user opens a previously copied `/search?...` URL
- **THEN** the query, filters, sort, and page are restored

#### Scenario: Back navigation restores the previous search

- **WHEN** the user navigates from one search to another and presses browser back
- **THEN** the previous search parameters and results are restored

### Requirement: Debounced typeahead with keyboard navigation

The search box SHALL provide a typeahead suggestion list sourced from
`GET /api/tickers/search`. Input MUST be debounced so that requests are not issued on
every keystroke, and in-flight requests MUST be cancelled when newer input arrives. The
suggestion list MUST be navigable by keyboard: Down/Up move the active option, Enter
selects it, and Escape dismisses the list.

#### Scenario: Typing shows debounced suggestions

- **WHEN** the user types `SBIN` into the search box
- **THEN** a suggestion list appears containing matching tickers such as `SBIN`
- **THEN** the request is debounced rather than fired on every keystroke

#### Scenario: Arrow keys and Enter select a suggestion

- **WHEN** the suggestion list is open and the user presses the Down arrow then Enter
- **THEN** the highlighted suggestion becomes the active option and is selected
- **THEN** the app navigates to that ticker's detail view

#### Scenario: Escape dismisses suggestions

- **WHEN** the suggestion list is open and the user presses Escape
- **THEN** the list closes
- **THEN** the typed text is preserved

#### Scenario: Stale responses are ignored

- **WHEN** the user types a new query before the previous request resolves
- **THEN** the earlier in-flight request is cancelled
- **THEN** only suggestions for the latest query are displayed

### Requirement: Search box is an accessible combobox

The search box SHALL implement the WAI-ARIA combobox pattern. It MUST expose the input
with `role="combobox"`, `aria-expanded`, `aria-controls`, and `aria-activedescendant`,
and the suggestion list with `role="listbox"` and `role="option"` children. The active
option MUST be communicated to assistive technology as the user navigates.

#### Scenario: Combobox semantics are exposed

- **WHEN** the search box receives focus
- **THEN** the input exposes `role="combobox"` and a valid `aria-controls` reference
- **THEN** `aria-expanded` reflects whether the suggestion list is open

#### Scenario: Active option is announced

- **WHEN** the user moves the active option with the keyboard
- **THEN** `aria-activedescendant` points at the active option's id
- **THEN** assistive technology can identify the active suggestion

### Requirement: Rich, informative result rows

Each search/list result SHALL be rendered as a rich row showing at least the ticker, the
company name, the sector, and the exchange. When the query matches part of the ticker or
company name, the matched substring MUST be visually highlighted. Selecting a row MUST
navigate to that ticker's detail view.

#### Scenario: Row shows catalog fields

- **WHEN** a result for `SBIN` / "State Bank of India" is rendered
- **THEN** the row displays `SBIN`, "State Bank of India", the sector, and `NSE`

#### Scenario: Matched substring is highlighted

- **WHEN** the user searches `bank`
- **THEN** the substring `bank` is highlighted within matching ticker or company-name text

#### Scenario: Selecting a row opens the ticker detail

- **WHEN** the user activates a result row
- **THEN** the app navigates to that ticker's detail view

### Requirement: Sector filtering, sorting, and pagination

The results page SHALL allow filtering by sector, sorting (at minimum by relevance and by
ticker alphabetically), and pagination over `/api/tickers`. Filtering and pagination MUST
be server-driven using the API's `sector`, `page`, and `page_size` parameters. The sector
filter options MUST be derived from the catalog rather than a hardcoded frontend list.

#### Scenario: Filtering by sector narrows results

- **WHEN** the user applies the `Finance` sector filter
- **THEN** every returned row has sector `Finance`
- **THEN** the result total updates to reflect the filter

#### Scenario: Sorting reorders results

- **WHEN** the user sorts by ticker ascending
- **THEN** results are ordered alphabetically by ticker

#### Scenario: Pagination advances and is reflected in the URL

- **WHEN** the user moves to the next page of results
- **THEN** the next page of results is requested from the API
- **THEN** the page number in the URL updates

#### Scenario: Sector options come from the catalog

- **WHEN** the filter controls are rendered
- **THEN** available sectors reflect the catalog's sectors
- **THEN** the frontend does not hardcode the full set of sector names

### Requirement: Browse-by-sector discovery

The landing page SHALL offer a browse-by-sector experience for users who do not yet know a
specific ticker. Selecting a sector MUST navigate to the results page filtered to that
sector.

#### Scenario: Browsing a sector lists its tickers

- **WHEN** the user selects a sector from the landing-page browse view
- **THEN** the app navigates to `/search?sector=<selected>`
- **THEN** the results show tickers belonging to that sector

#### Scenario: Browse view is shown when there is no active search

- **WHEN** the landing page is shown with no query entered
- **THEN** a browse-by-sector entry point and/or popular tickers are displayed

### Requirement: Clear loading, empty, and error states

The search experience SHALL present explicit states for loading, no results, and request
failure. The empty state MUST offer guidance to change the query or filters, and the error
state MUST offer a retry action. The UI MUST NOT present an empty list as if it were a
successful zero-result search when the request failed.

#### Scenario: Loading state is shown during a request

- **WHEN** a search or list request is in flight
- **THEN** a loading indicator is shown
- **THEN** previous results remain visible or are replaced by a skeleton, not a blank error

#### Scenario: Empty state guides the user

- **WHEN** a query returns no results
- **THEN** the UI shows a "no results" message with suggestions to broaden the query or clear filters

#### Scenario: Error state offers retry

- **WHEN** the search or list request fails
- **THEN** the UI shows an error message and a retry control
- **THEN** retrying re-issues the request

### Requirement: Recent searches are remembered

The search experience SHALL retain a small, capped list of the user's recent queries in
`localStorage` and SHALL surface them on the landing page when the search box is focused
and empty. Recent searches MUST be clearable by the user.

#### Scenario: Recent queries are offered on an empty focus

- **WHEN** the user focuses the empty search box after having searched before
- **THEN** recent queries are listed and selecting one reruns that search

#### Scenario: Recent searches are capped and clearable

- **WHEN** the user clears their recent searches
- **THEN** the stored list becomes empty
- **THEN** the remembered list never exceeds its configured maximum size

### Requirement: Search UI is responsive and reuses the existing design language

The search page SHALL be usable on mobile and desktop widths and MUST reuse the existing
Tailwind styling conventions in the frontend. Interactive controls MUST be reachable and
operable by touch and keyboard, and text MUST remain legible at small widths.

#### Scenario: Layout adapts to small screens

- **WHEN** the results page is viewed at a mobile viewport width
- **THEN** the search controls and result rows stack and remain fully operable
- **THEN** no horizontal scrolling of primary content is required

#### Scenario: Controls are keyboard reachable

- **WHEN** the user tabs through the search page
- **THEN** the search box, filter, sort, and pagination controls receive focus in a logical order