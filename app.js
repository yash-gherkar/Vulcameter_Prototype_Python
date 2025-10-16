document.addEventListener('DOMContentLoaded', () => {
  $('#testKeys').select2({
    data: [
      { id: '290001', text: '290001' },
      { id: '290002', text: '290002' },
      { id: '290003', text: '290003' },
      { id: '290004', text: '290004' },
      { id: '290005', text: '290005' },
      { id: '290006', text: '290006' }
    ]
  });

  const figureKeys = [
    'SP_Vulkameter_EP',
    'SP_Vulkameter_EV',
    'NG_Vulkameter_EV_OS',
    'NG_Vulkameter_EV_MS',
    'NG_Vulkameter_EV_US',
    'NG_Vulkameter_EV_all'
  ];

  figureKeys.forEach(fk => {
    $('#figureKeys').append(new Option(fk, fk));
  });

  $('#selectAllFigures').click(() => {
    $('#figureKeys').val(figureKeys).trigger('change');
  });

  $('#clearAllFigures').click(() => {
    $('#figureKeys').val(null).trigger('change');
  });

  // Tab switching
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = btn.getAttribute('data-tab');
      document.querySelectorAll('main > section').forEach(sec => sec.classList.add('hidden'));
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active', 'border-blue-600', 'text-blue-600'));
      document.getElementById(target).classList.remove('hidden');
      btn.classList.add('active', 'border-blue-600', 'text-blue-600');
    });
  });

  const isElectron = !!window.electronAPI;

  $('#plotBtn').click(async () => {
    const testKeys = $('#testKeys').val();
    const selectedFigures = $('#figureKeys').val();
    if (!testKeys.length || !selectedFigures.length) {
      alert("Select both test keys and figure keys.");
      return;
    }

    $('#spPlotsContainer').empty();
    $('#ngPlotsContainer').empty();

    for (const fk of selectedFigures) {
      try {
        let plotSpec;

        if (isElectron) {
          plotSpec = await window.electronAPI.generatePlot({ testKeys, figureKey: fk });
        } else {
          const res = await fetch('http://localhost:5000/generate-plot', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ testKeys, figureKey: fk })
          });
          if (!res.ok) throw new Error(await res.text());
          plotSpec = await res.json();
        }

        const containerId = `plot-${fk}`;
        const containerDiv = document.createElement('div');
        containerDiv.id = containerId;
        containerDiv.className = 'mb-10';
        const target = fk.includes('NG') ? '#ngPlotsContainer' : '#spPlotsContainer';
        document.querySelector(target).appendChild(containerDiv);

        Plotly.newPlot(containerId, plotSpec.data, plotSpec.layout);

        // Switch tab
        if (fk.includes('NG')) {
          document.querySelector('[data-tab="tab2"]').click();
        } else {
          document.querySelector('[data-tab="tab3"]').click();
        }
      } catch (err) {
        console.error(err);
        alert(`Error generating ${fk}:\n${err}`);
      }
    }
  });
});


document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    const target = btn.getAttribute('data-tab');

    // Hide all tabs
    document.querySelectorAll('main > section').forEach(sec => sec.classList.add('hidden'));
    // Reset all tab buttons
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active', 'border-blue-600', 'text-blue-600'));

    // Show the selected tab
    const section = document.getElementById(target);
    section.classList.remove('hidden');
    btn.classList.add('active', 'border-blue-600', 'text-blue-600');

    // Resize all Plotly charts in the now-visible tab
    const charts = section.querySelectorAll('.js-plotly-plot');
    charts.forEach(chart => {
      Plotly.Plots.resize(chart);
    });
  });
});
