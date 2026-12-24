import { useState, useEffect } from "react";
import { safeLocalStorage } from "../utils/storage";

const STORAGE_KEY = "clickEvents";

export const useTimestamp = ({ eventName }) => {
  const [events, setEvents] = useState(() => {
    const storedEvents = safeLocalStorage.getItem(STORAGE_KEY);
    return storedEvents ? JSON.parse(storedEvents) : [];
  });

  const handleClick = () => {
    const newEvent = { eventName, timestamp: new Date().getTime() };
    setEvents([...events, newEvent]);
    safeLocalStorage.setItem(
      STORAGE_KEY,
      JSON.stringify([...events, newEvent]),
    );
  };

  useEffect(() => {
    const storedEvents = safeLocalStorage.getItem(STORAGE_KEY);
    if (storedEvents) {
      setEvents(JSON.parse(storedEvents));
    }
  }, []);

  return { events, handleClick };
};
