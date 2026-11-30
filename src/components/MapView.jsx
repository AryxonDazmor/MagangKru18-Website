import { useEffect, useRef } from 'react';
import L from 'leaflet';

// Sharp Directional Navigation Arrow (SVG)
const createArrowIcon = (heading) => L.divIcon({
  className: 'boat-heading-marker',
  html: `
    <div style="transform: rotate(${heading}deg); transform-origin: center; width: 32px; height: 32px; display: flex; align-items: center; justify-content: center;">
      <svg width="26" height="26" viewBox="0 0 24 24" fill="none" style="filter: drop-shadow(0 0 6px #00f0ff);">
        <polygon points="12,2 22,21 12,16 2,21" fill="#00f0ff" stroke="#0f172a" stroke-width="2" />
      </svg>
    </div>
  `,
  iconSize: [32, 32],
  iconAnchor: [16, 16],
});

export default function MapView({ telemetry, activeVenue }) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markerRef = useRef(null);
  const trackRef = useRef(null);
  const hasLiveGpsRef = useRef(false);

  // 1. Initialize Map
  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;

    // Default start center (Danau 8 ITB or Active Venue)
    const initialLat = activeVenue?.defaultCenter?.[0] || -6.8915;
    const initialLng = activeVenue?.defaultCenter?.[1] || 107.6107;

    const map = L.map(mapContainerRef.current, {
      center: [initialLat, initialLng],
      zoom: 16,
    });
    mapInstanceRef.current = map;

    // Invalidate size once DOM settles
    const timer = setTimeout(() => {
      map.invalidateSize();
    }, 250);

    // OpenStreetMap Base Layer
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    // OpenSeaMap Marine Markers Layer
    L.tileLayer('https://tiles.openseamap.org/seamark/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenSeaMap',
    }).addTo(map);

    // Initial Boat Marker
    markerRef.current = L.marker([initialLat, initialLng], { icon: createArrowIcon(0) })
      .addTo(map)
      .bindPopup("<b>Claudio Tampan</b>");

    // Trajectory Trail
    trackRef.current = L.polyline([], {
      color: '#00f0ff',
      weight: 3,
      opacity: 0.8,
    }).addTo(map);

    // Cleanup for React 19 StrictMode
    return () => {
      clearTimeout(timer);
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

  // Pan to venue when venue dropdown changes
  useEffect(() => {
    if (!mapInstanceRef.current || !activeVenue?.defaultCenter) return;
    if (!hasLiveGpsRef.current) {
      mapInstanceRef.current.flyTo(activeVenue.defaultCenter, 17, { duration: 1 });
      if (markerRef.current) {
        markerRef.current.setLatLng(activeVenue.defaultCenter);
      }
    }
  }, [activeVenue]);

  // 2. Update Boat Telemetry
  useEffect(() => {
    // Safe lookup for both contract and legacy formats
    const lat = Number(telemetry?.latitude ?? telemetry?.lat);
    const lng = Number(telemetry?.longitude ?? telemetry?.lon ?? telemetry?.lng);
    const heading = Number(telemetry?.heading ?? telemetry?.heading_deg ?? telemetry?.cog_deg ?? 0);
    const speed = Number(telemetry?.speed ?? telemetry?.sog_ms ?? 0);

    if (!Number.isFinite(lat) || !Number.isFinite(lng) || (lat === 0 && lng === 0)) return;

    hasLiveGpsRef.current = true;
    const newPos = [lat, lng];

    if (markerRef.current) {
      markerRef.current.setLatLng(newPos);
      markerRef.current.setIcon(createArrowIcon(heading));
      markerRef.current.setPopupContent(`
        <b>🚤 Claudio Tampan</b><br/>
        <b>Speed:</b> ${speed.toFixed(1)} m/s (${(speed * 1.943844).toFixed(1)} kts)<br/>
        <b>Heading:</b> ${heading.toFixed(0)}°<br/>
        <b>Pos:</b> ${lat.toFixed(6)}, ${lng.toFixed(6)}
      `);
    }

    if (trackRef.current) {
      trackRef.current.addLatLng(newPos);
    }

    if (mapInstanceRef.current) {
      mapInstanceRef.current.panTo(newPos, { animate: true });
    }
  }, [telemetry]);

  return (
    <div 
      ref={mapContainerRef} 
      style={{ width: '100%', height: '100%', minHeight: '450px', borderRadius: '8px' }} 
    />
  );
}
