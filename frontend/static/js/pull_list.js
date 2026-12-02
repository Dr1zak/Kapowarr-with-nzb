const PullEls = {
	table: document.querySelector('#pull-list'),
	message: document.querySelector('#pull-message'),
	week: document.querySelector('#current-week'),
	show: document.querySelector('#show-button'),
	titleFilter: document.querySelector('#title-filter'),
	buttons: {
		refresh: document.querySelector('#refresh-button'),
		previous: document.querySelector('#previous-week'),
		next: document.querySelector('#next-week')
	},
	entry: document.querySelector('.pre-build-els .list-entry')
};

var shown = new Date();
var releases = [];

function isoDate(d) {
	// Local date as YYYY-MM-DD
	return d.toLocaleString('en-CA').slice(0, 10);
};

function isFirstIssue(issueNumber) {
	return parseFloat(issueNumber) === 1;
};

var apiKey = null;

function showReleases() {
	const show = PullEls.show.value;
	const filter = PullEls.titleFilter.value.trim().toLowerCase();
	const shownReleases = releases.filter(r =>
		(show === 'all'
			|| (show === 'first' && isFirstIssue(r.issue_number))
			|| (show === 'library' && r.volume_id !== null)
			|| (show === 'new' && r.volume_id === null))
		&& r.volume_title.toLowerCase().includes(filter)
	);

	PullEls.message.innerText =
		`${shownReleases.length} of ${releases.length} releases`;
	PullEls.table.innerHTML = '';
	shownReleases.forEach(r => {
		const entry = PullEls.entry.cloneNode(true);
		const link = entry.querySelector('.volume-link');
		link.innerText = r.volume_title;
		const status = entry.querySelector('.status-column');
		if (r.volume_id !== null) {
			link.href = `${url_base}/volumes/${r.volume_id}`;
			status.innerText = r.downloaded ? 'Downloaded' : 'In library';
			status.classList.add('status-downloaded');
			if (r.issue_id !== null && !r.downloaded)
				entry.querySelector('.action-column').appendChild(
					createSearchButton(apiKey, r.volume_id, r.issue_id)
				);
		} else {
			link.href = `https://comicvine.gamespot.com/volume/4050-${r.volume_cv_id}/`;
			link.target = '_blank';
			const add = document.createElement('a');
			add.href = `${url_base}/add?q=4050-${r.volume_cv_id}`;
			add.innerText = 'Add';
			status.appendChild(add);
		};
		entry.querySelector('.issue-column').innerText = `#${r.issue_number}`;
		entry.querySelector('.title-column').innerText = r.title || '';
		PullEls.table.appendChild(entry);
	});
};

function fillPullList(api_key) {
	PullEls.message.innerText = 'Loading (this can take a moment the first time)...';
	PullEls.table.innerHTML = '';
	fetchAPI('/pulllist', api_key, {date: isoDate(shown)})
	.then(json => {
		const start = new Date(json.result.start + 'T00:00');
		const end = new Date(json.result.end + 'T00:00');
		const fmt = d => d.toLocaleDateString('default', {day: 'numeric', month: 'short'});
		PullEls.week.innerText = `${fmt(start)} - ${fmt(end)} ${end.getFullYear()}`;
		releases = json.result.releases;
		showReleases();
	})
	.catch(e => {
		PullEls.message.innerText = e.status === 509
			? 'The ComicVine rate limit is reached. Try again later.'
			: 'Loading the releases failed.';
	});
};

function moveWeek(api_key, delta) {
	shown = new Date(shown.getFullYear(), shown.getMonth(), shown.getDate() + 7 * delta);
	fillPullList(api_key);
};

// code run on load
usingApiKey()
.then(api_key => {
	apiKey = api_key;
	fillPullList(api_key);
	PullEls.buttons.refresh.onclick = e => fillPullList(api_key);
	PullEls.buttons.previous.onclick = e => moveWeek(api_key, -1);
	PullEls.buttons.next.onclick = e => moveWeek(api_key, 1);
	PullEls.week.onclick = e => {
		shown = new Date();
		fillPullList(api_key);
	};
	PullEls.show.onchange = showReleases;
	PullEls.titleFilter.oninput = showReleases;
});
