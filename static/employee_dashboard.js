async function fetchMetrics(){
  try {
    const res = await fetch('/api/dashboard_metrics');
    const data = await res.json();
    if(data.error){
      console.error(data.error);
      return;
    }

    document.getElementById('total-cards').innerText = data.total_cards || 0;

    // Top creators
    const topUl = document.getElementById('top-creators');
    topUl.innerHTML = '';
    (data.top_creators || []).forEach(tc => {
      const li = document.createElement('li');
      li.innerText = `${tc.user} — ${tc.count}`;
      topUl.appendChild(li);
    });

    // Cards by list
    const labels = (data.cards_by_list || []).map(x => x.list_name);
    const counts = (data.cards_by_list || []).map(x => x.count);
    const ctx1 = document.getElementById('cardsByListChart').getContext('2d');
    if(window.cardsByListChart) window.cardsByListChart.destroy();
    window.cardsByListChart = new Chart(ctx1, {
      type: 'bar',
      data: { labels: labels, datasets: [{ label: 'Cards', data: counts }] },
      options: { responsive: true, maintainAspectRatio: false }
    });

    // Cards by day
    const dayLabels = Object.keys(data.counts_by_day || {});
    const dayCounts = Object.values(data.counts_by_day || {});
    const ctx2 = document.getElementById('cardsByDayChart').getContext('2d');
    if(window.cardsByDayChart) window.cardsByDayChart.destroy();
    window.cardsByDayChart = new Chart(ctx2, {
      type: 'line',
      data: { labels: dayLabels, datasets: [{ label: 'Cards created', data: dayCounts, fill: true }] },
      options: { responsive: true, maintainAspectRatio: false }
    });
  } catch (e) {
    console.error('Failed to fetch metrics', e);
  }
}

// Initialize
fetchMetrics();
const socket = io();
socket.on('refresh_data', data => {
  console.log('Refresh signal received', data);
  fetchMetrics();
});
