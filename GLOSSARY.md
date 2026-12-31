# Scruffy

Scruffy removes requested media a set time after it becomes available, reminding the requester first.

## Language

**Request**:
One person's ask in Seerr for a movie or for specific seasons of a show. Scruffy only deals with approved requests; approval itself belongs to Seerr.
_Avoid_: Item, media request

**Requester**:
The person whose request it is.
_Avoid_: User, owner

**Processing**:
An approved request whose media is not fully available yet, so its retention period has not started. Missing specials do not count unless only specials were requested.
_Avoid_: Pending, unavailable, downloading

**Leaving soon**:
A request that has reached its reminder window, including one already due for deletion.
_Avoid_: Deleted soon, approaching deletion, needs attention

**Due for deletion**:
A request with no days left, which the next process run may delete.
_Avoid_: Expired, overdue, scheduled for deletion

**Reminder window**:
The final days of the retention period, starting when a reminder becomes due.
_Avoid_: Warning period, reminder threshold

**Extension**:
A one-time addition of days to a request's retention period.
_Avoid_: Renewal, snooze

**Digest**:
A periodic email listing, library-wide, the media expected to be deleted before the next digest and the media deleted since the last one.
_Avoid_: Summary, mass email, newsletter

**Subscriber**:
A person with access to the library who receives the digest. Everyone is one until they unsubscribe, which leaves their other emails alone.
_Avoid_: Recipient, user

**Schedule**:
When a job runs by itself, as a cron expression that can be switched off. A job has at most one.
_Avoid_: Trigger, cron job

**Seerr account**:
The person Seerr knows behind a Plex sign-in. Having one is what gives access to Scruffy.
_Avoid_: Imported user, Plex user
