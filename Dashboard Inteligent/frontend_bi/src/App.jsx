import { useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer } from 'recharts';
import './App.css';

function App() {
  const [question, setQuestion] = useState('');
  const [dashboardData, setDashboardData] = useState(null);
  const [loading, setLoading] = useState(false);

  // Fonction pour envoyer la question à Django
  const genererDashboard = async () => {
    setLoading(true);
    try {
      const response = await fetch('http://127.0.0.1:8000/api/generate/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question })
      });
      const data = await response.json();
      setDashboardData(data.dashboard);
    } catch (error) {
      console.error("Erreur de connexion avec l'API", error);
    }
    setLoading(false);
  };

  // Fonction pour formater les données pour Recharts (fusionner 'labels' et 'data')
  const formatChartData = (labels, data) => {
    return labels.map((label, index) => ({
      name: label,
      valeur: data[index]
    }));
  };

  return (
    <div style={{ padding: '2rem', fontFamily: 'sans-serif' }}>
      <h1>🤖 BI IA Dashboard </h1>
      
      {/* Barre de recherche */}
      <div style={{ marginBottom: '2rem' }}>
        <input 
          type="text" 
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ex: Affiche moi le total des ventes et les revenus par catégorie..."
          style={{ width: '60%', padding: '10px', fontSize: '16px' }}
        />
        <button onClick={genererDashboard} disabled={loading} style={{ padding: '10px 20px', fontSize: '16px', marginLeft: '10px' }}>
          {loading ? 'Génération...' : 'Analyser'}
        </button>
      </div>

      {/* Affichage Dynamique du Dashboard */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '20px' }}>
        {dashboardData && dashboardData.map((element) => {
          
          // 1. Si l'IA a choisi une MetricCard
          if (element.type === 'MetricCard') {
            return (
              <div key={element.id} style={{ border: '1px solid #ccc', padding: '20px', borderRadius: '8px', minWidth: '250px', backgroundColor: '#f9f9f9' }}>
                <h3 style={{ margin: '0 0 10px 0', color: '#555' }}>{element.title}</h3>
                <h2 style={{ margin: 0, color: '#007bff' }}>
                  {/* Formatage du nombre avec séparateurs de milliers */}
                  {new Intl.NumberFormat('fr-FR').format(element.value)}
                </h2>
              </div>
            );
          }

          // 2. Si l'IA a choisi un BarChart
          if (element.type === 'BarChart') {
            const chartData = formatChartData(element.labels, element.data);
            return (
              <div key={element.id} style={{ border: '1px solid #ccc', padding: '20px', borderRadius: '8px', width: '100%', height: '400px' }}>
                <h3 style={{ textAlign: 'center' }}>{element.title}</h3>
                <ResponsiveContainer width="100%" height="90%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip formatter={(value) => new Intl.NumberFormat('fr-FR').format(value)} />
                    <Bar dataKey="valeur" fill="#8884d8" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            );
          }

          return null;
        })}
      </div>
    </div>
  );
}

export default App;