# The bugs planted in shiftline. The caller defines try NAME OLD NEW.
try 'no bug' 'def build(' 'def build('
try 'events at one instant are not sorted' 'sorted(batch, key=_sort_key)' 'batch'
try 'an instant is tried only once through' 'progress = True
                    break' 'break'
try 'an event on the watermark is applied early' 'self._pending[0][0] < before' 'self._pending[0][0] <= before'
try 'a repeat of an applied event is accepted' 'self._seen.add(event)' 'pass'
try 'a late event is accepted after its time' 'if too_old or passed:' 'if too_old:'
try 'a courier can go off shift with an order' 'if shift is None or courier.legs:' 'if shift is None:'
try 'anybody can move an order' 'if event.actor_id != owner:' 'if False:'
try 'a cancelled order stays with its courier' '.legs.pop(event.order_id, None)' '.legs.get(event.order_id)'
