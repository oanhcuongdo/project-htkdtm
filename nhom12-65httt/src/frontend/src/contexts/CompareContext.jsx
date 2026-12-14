
import {
  createContext,
  useContext,
  useState
} from 'react';

import {
  MAX_COMPARE_ROOMS,
  normalizeRoomId,
  isValidCompareId
} from '../utils/compareUtils';

const CompareContext = createContext(null);

export function CompareProvider({ children }) {
  const [selectedRooms, setSelectedRooms] = useState([]);

  // Them phong
  function addRoom(listing) {
    if (!isValidCompareId(listing?.fact_id)) {
      return;
    }

    const factId = normalizeRoomId(listing.fact_id);

    setSelectedRooms(previous => {
      const exists = previous.some(
        room => room.fact_id === factId
      );

      if (
        exists ||
        previous.length >= MAX_COMPARE_ROOMS
      ) {
        return previous;
      }

      return [
        ...previous,
        {
          ...listing,
          fact_id: factId
        }
      ];
    });
  }

  // Xoa mot phong
  function removeRoom(factId) {
    const id = normalizeRoomId(factId);

    setSelectedRooms(previous =>
      previous.filter(room => room.fact_id !== id)
    );
  }

  // Xoa tat ca
  function clearRooms() {
    setSelectedRooms([]);
  }

  // Kiem tra phong da duoc chon
  function isSelected(factId) {
    const id = normalizeRoomId(factId);

    return selectedRooms.some(
      room => room.fact_id === id
    );
  }

  return (
    <CompareContext.Provider
      value={{
        selectedRooms,
        addRoom,
        removeRoom,
        clearRooms,
        isSelected,
        count: selectedRooms.length
      }}
    >
      {children}
    </CompareContext.Provider>
  );
}

export function useCompare() {
  const context = useContext(CompareContext);

  if (!context) {
    throw new Error(
      'useCompare must be used within CompareProvider'
    );
  }

  return context;
}
