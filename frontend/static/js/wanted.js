const WantedEls = {
	table: document.querySelector('#wanted-list'),
	total: document.querySelector('#wanted-total'),
	selectAll: document.querySelector('#select-all'),
	sort: document.querySelector('#sort-button'),
	titleFilter: document.querySelector('#title-filter'),
	pageNumber: document.querySelector('#page-number'),
	buttons: {
		refresh: document.querySelector('#refresh-button'),
		searchSelected: document.querySelector('#search-selected-button'),
		searchAll: document.querySelector('#search-all-button'),
		previous: document.querySelector('#previous-page'),
		next: document.querySelector('#next-page')
	},
	entry: document.querySelector('.pre-build-els .list-entry')
};

var offset = 0;
var total = 0;

function fillList(api_key) {
	fetchAPI('/wanted', api_key, {
		offset: offset,
		sort: WantedEls.sort.value,
		title: encodeURIComponent(WantedEls.titleFilter.value.trim())
	})
	.then(json => {
		total = json.result.total;
		WantedEls.total.innerText = `${total} missing issue${total === 1 ? '' : 's'}`;
		WantedEls.pageNumber.innerText = `Page ${offset + 1}`;
		WantedEls.selectAll.checked = false;
		WantedEls.table.innerHTML = '';
		json.result.issues.forEach(issue => {
			const entry = WantedEls.entry.cloneNode(true);
			entry.dataset.id = issue.id;
			const link = entry.querySelector('.volume-link');
			link.href = `${url_base}/volumes/${issue.volume_id}`;
			link.innerText = issue.volume_year
				? `${issue.volume_title} (${issue.volume_year})`
				: issue.volume_title;
			entry.querySelector('.issue-column').innerText = `#${issue.issue_number}`;
			entry.querySelector('.title-column').innerText = issue.title || '';
			entry.querySelector('.date-column').innerText = issue.date || 'Unknown';
			WantedEls.table.appendChild(entry);
		});
	});
};

function search(api_key, issue_ids) {
	sendAPI('POST', '/wanted/search', api_key, {},
		issue_ids ? {issue_ids: issue_ids} : {title: WantedEls.titleFilter.value.trim()}
	)
	.then(response => response.json())
	.then(json => {
		WantedEls.total.innerText = `Started ${json.result.tasks} search${json.result.tasks === 1 ? '' : 'es'}. See System > Tasks.`;
	});
};

function searchSelected(api_key) {
	const ids = [...WantedEls.table.querySelectorAll('input:checked')]
		.map(e => parseInt(e.closest('tr').dataset.id));
	if (ids.length) search(api_key, ids);
};

function searchAll(api_key) {
	if (confirm(`Search for all ${total} missing issues? This can use a lot of the API calls of your indexers.`))
		search(api_key, null);
};

// code run on load
usingApiKey()
.then(api_key => {
	fillList(api_key);
	const restart = () => {
		offset = 0;
		fillList(api_key);
	};
	WantedEls.sort.onchange = restart;
	var filterTimer;
	WantedEls.titleFilter.oninput = e => {
		// Wait until the user stops typing
		clearTimeout(filterTimer);
		filterTimer = setTimeout(restart, 300);
	};
	WantedEls.buttons.refresh.onclick = e => fillList(api_key);
	WantedEls.buttons.searchSelected.onclick = e => searchSelected(api_key);
	WantedEls.buttons.searchAll.onclick = e => searchAll(api_key);
	WantedEls.buttons.previous.onclick = e => {
		if (offset === 0) return;
		offset--;
		fillList(api_key);
	};
	WantedEls.buttons.next.onclick = e => {
		if ((offset + 1) * 50 >= total) return;
		offset++;
		fillList(api_key);
	};
	WantedEls.selectAll.onchange = e =>
		WantedEls.table.querySelectorAll('input').forEach(
			i => i.checked = WantedEls.selectAll.checked
		);
});
