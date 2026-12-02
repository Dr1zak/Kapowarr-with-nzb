const CalEls = {
	table: document.querySelector('#calendar-list'),
	empty: document.querySelector('#calendar-empty'),
	month: document.querySelector('#current-month'),
	buttons: {
		refresh: document.querySelector('#refresh-button'),
		previous: document.querySelector('#previous-month'),
		next: document.querySelector('#next-month')
	},
	dateRow: document.querySelector('.pre-build-els .date-row'),
	entry: document.querySelector('.pre-build-els .list-entry')
};

const today = new Date();
var shown = new Date(today.getFullYear(), today.getMonth(), 1);

function isoDate(d) {
	// Local date as YYYY-MM-DD
	return d.toLocaleString('en-CA').slice(0, 10);
};

function issueStatus(issue) {
	if (issue.downloaded) return ['Downloaded', 'status-downloaded'];
	if (!issue.monitored) return ['Unmonitored', 'status-unmonitored'];
	if (issue.date > isoDate(today)) return ['Upcoming', 'status-upcoming'];
	return ['Missing', 'status-missing'];
};

function fillCalendar(api_key) {
	const end = new Date(shown.getFullYear(), shown.getMonth() + 1, 0);
	CalEls.month.innerText = shown.toLocaleString('default', {month: 'long', year: 'numeric'});
	fetchAPI('/calendar', api_key, {start: isoDate(shown), end: isoDate(end)})
	.then(json => {
		CalEls.table.innerHTML = '';
		CalEls.empty.classList.toggle('hidden', json.result.length > 0);
		let lastDate = null;
		json.result.forEach(issue => {
			if (issue.date !== lastDate) {
				const dateRow = CalEls.dateRow.cloneNode(true);
				dateRow.querySelector('th').innerText = new Date(issue.date + 'T00:00')
					.toLocaleDateString('default', {weekday: 'long', day: 'numeric', month: 'long'});
				CalEls.table.appendChild(dateRow);
				lastDate = issue.date;
			};

			const entry = CalEls.entry.cloneNode(true);
			const link = entry.querySelector('.volume-link');
			link.href = `${url_base}/volumes/${issue.volume_id}`;
			link.innerText = issue.volume_year
				? `${issue.volume_title} (${issue.volume_year})`
				: issue.volume_title;
			entry.querySelector('.issue-column').innerText = `#${issue.issue_number}`;
			entry.querySelector('.title-column').innerText = issue.title || '';
			const [text, cls] = issueStatus(issue);
			const status = entry.querySelector('.status-column');
			status.innerText = text;
			status.classList.add(cls);
			if (cls === 'status-missing')
				entry.querySelector('.action-column').appendChild(
					createSearchButton(api_key, issue.volume_id, issue.id)
				);
			CalEls.table.appendChild(entry);
		});
	});
};

function moveMonth(api_key, delta) {
	shown = new Date(shown.getFullYear(), shown.getMonth() + delta, 1);
	fillCalendar(api_key);
};

// code run on load
usingApiKey()
.then(api_key => {
	fillCalendar(api_key);
	CalEls.buttons.refresh.onclick = e => fillCalendar(api_key);
	CalEls.buttons.previous.onclick = e => moveMonth(api_key, -1);
	CalEls.buttons.next.onclick = e => moveMonth(api_key, 1);
	CalEls.month.onclick = e => {
		shown = new Date(today.getFullYear(), today.getMonth(), 1);
		fillCalendar(api_key);
	};
});
