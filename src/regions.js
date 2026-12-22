/**
 * Where you can go.
 *
 * Nothing here limits the game -- any place name reaches any road on Earth,
 * because OSRM and Nominatim do not care about this list. It exists so the
 * screen opens with somewhere worth driving rather than an empty text box.
 *
 * The drives are real roads chosen for being worth the trip: ghat sections,
 * coastal runs, valley roads. Maharashtra and Jharkhand are filled in; the
 * rest of India and the other countries take a typed place name, scoped to
 * the chosen country so a name shared by two of them resolves to the right one.
 */

/** A drive is a start, an end, and why you would. */
const drive = (name, from, to, note) => ({ name, from, to, note })

export const INDIA_STATES = [
  {
    name: 'Maharashtra', code: 'Maharashtra',
    drives: [
      drive('Bhor Ghat', 'Lonavala, Maharashtra', 'Khopoli, Maharashtra',
        'The old Mumbai–Pune road down the escarpment.'),
      drive('Tamhini Ghat', 'Mulshi, Maharashtra', 'Tamhini, Maharashtra',
        'Through the Sahyadris to the Konkan, green the whole way.'),
      drive('Malshej Ghat', 'Kalyan, Maharashtra', 'Malshej Ghat, Maharashtra',
        'Hairpins, waterfalls and a long climb.'),
      drive('Mahabaleshwar', 'Panchgani, Maharashtra', 'Mahabaleshwar, Maharashtra',
        'Plateau road between the hill stations.'),
      drive('Amboli Ghat', 'Sawantwadi, Maharashtra', 'Amboli, Maharashtra',
        'The wettest ghat in the state.'),
      drive('Konkan coast', 'Ratnagiri, Maharashtra', 'Ganpatipule, Maharashtra',
        'Coast road along the Arabian Sea.'),
    ],
  },
  {
    name: 'Jharkhand', code: 'Jharkhand',
    drives: [
      drive('Patratu Valley', 'Ranchi, Jharkhand', 'Patratu, Jharkhand',
        'The serpentine descent into the valley.'),
      drive('Netarhat', 'Latehar, Jharkhand', 'Netarhat, Jharkhand',
        'Up to the hill station they call the queen of the plateau.'),
      drive('Ranchi to Hazaribagh', 'Ranchi, Jharkhand', 'Hazaribagh, Jharkhand',
        'Across the plateau through sal forest.'),
      drive('Dassam Falls', 'Ranchi, Jharkhand', 'Taimara, Jharkhand',
        'Out to the falls on the Kanchi river.'),
      drive('Deoghar', 'Dumka, Jharkhand', 'Deoghar, Jharkhand',
        'Temple town road across the eastern plateau.'),
    ],
  },
  // The rest take a typed place name, scoped to the state.
  { name: 'Karnataka', code: 'Karnataka', drives: [] },
  { name: 'Kerala', code: 'Kerala', drives: [] },
  { name: 'Tamil Nadu', code: 'Tamil Nadu', drives: [] },
  { name: 'Himachal Pradesh', code: 'Himachal Pradesh', drives: [] },
  { name: 'Uttarakhand', code: 'Uttarakhand', drives: [] },
  { name: 'Jammu and Kashmir', code: 'Jammu and Kashmir', drives: [] },
  { name: 'Ladakh', code: 'Ladakh', drives: [] },
  { name: 'Sikkim', code: 'Sikkim', drives: [] },
  { name: 'Meghalaya', code: 'Meghalaya', drives: [] },
  { name: 'Goa', code: 'Goa', drives: [] },
  { name: 'Rajasthan', code: 'Rajasthan', drives: [] },
  { name: 'Gujarat', code: 'Gujarat', drives: [] },
  { name: 'Madhya Pradesh', code: 'Madhya Pradesh', drives: [] },
  { name: 'West Bengal', code: 'West Bengal', drives: [] },
  { name: 'Odisha', code: 'Odisha', drives: [] },
  { name: 'Bihar', code: 'Bihar', drives: [] },
  { name: 'Assam', code: 'Assam', drives: [] },
  { name: 'Punjab', code: 'Punjab', drives: [] },
  { name: 'Telangana', code: 'Telangana', drives: [] },
  { name: 'Andhra Pradesh', code: 'Andhra Pradesh', drives: [] },
]

/** ISO country codes, which is what Nominatim wants to narrow a search. */
export const COUNTRIES = [
  { name: 'India', code: 'in', states: INDIA_STATES },
  { name: 'Nepal', code: 'np', states: [] },
  { name: 'Sri Lanka', code: 'lk', states: [] },
  { name: 'Bhutan', code: 'bt', states: [] },
  { name: 'Italy', code: 'it', states: [] },
  { name: 'Switzerland', code: 'ch', states: [] },
  { name: 'France', code: 'fr', states: [] },
  { name: 'Norway', code: 'no', states: [] },
  { name: 'Japan', code: 'jp', states: [] },
  { name: 'New Zealand', code: 'nz', states: [] },
  { name: 'United States', code: 'us', states: [] },
  { name: 'United Kingdom', code: 'gb', states: [] },
]

export function countryByCode(code){
  return COUNTRIES.find((c)=>c.code===code)||COUNTRIES[0]
}

export function statesOf(code){
  return countryByCode(code).states
}

export function stateByName(code,name){
  return statesOf(code).find((s)=>s.name===name)||null
}
