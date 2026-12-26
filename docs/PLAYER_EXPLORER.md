# Player Explorer discovery

Player Explorer keeps its search field mounted as the discovery panel contracts into a results toolbar. The blank state requests the existing dataset directory and waits for a name or filter before querying players. Club and competition choices come from dataset metadata. Named seasons use previously observed profiles or the shared catalogue cache. A known-ID entry remains available where the API does not expose a complete season directory.

The same server-side query handles search, sorting, historical budget filters and pagination. The available orders are name A–Z, highest minutes first, highest goals first and youngest first. The order control shows the server's fixed direction for those attributes. With an active budget filter, the estimate at the cutoff supports both sort directions. The nationality field continues to accept the backend's existing values.

Tab session storage keeps the query, filters, sort, page size and offset. Clear All resets filters and preserves the search query. Clear search is a separate action. A budgeted result displays the eligible estimate at the selected historical cutoff. A non-budgeted result displays the latest known estimate.
