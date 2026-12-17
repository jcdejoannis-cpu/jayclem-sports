// Ville la plus proche, calculée sur le téléphone. La position GPS n'est ni envoyée ni enregistrée :
// seul le nom de la ville trouvée est gardé. La permission n'est demandée qu'au toucher de « Me localiser ».
export function villeLaPlusProche(villes) {
  return new Promise((resoudre, rejeter) => {
    if (!('geolocation' in navigator)) { rejeter(new Error('indisponible')); return; }
    navigator.geolocation.getCurrentPosition((pos) => {
      const { latitude: lat, longitude: lon } = pos.coords;
      let meilleure = null;
      let min = Infinity;
      for (const v of villes) {
        const d = (v.lat - lat) ** 2 + ((v.lon - lon) * Math.cos((lat * Math.PI) / 180)) ** 2;
        if (d < min) { min = d; meilleure = v.nom; }
      }
      resoudre(meilleure);
    }, (err) => rejeter(err), { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 });
  });
}
