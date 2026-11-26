**OpenAI didn’t make one PostgreSQL server do the work of 800 million users. It made sure that one server had to do only the work that needed a single writer.** Nearly 50 replicas shared the database reads, caches prevented many reads from reaching PostgreSQL at all, and OpenAI moved suitable write-heavy workloads to other databases. The January 2026 write-up describes **one primary for that PostgreSQL deployment**, not one database for all of ChatGPT. [OpenAI’s PostgreSQL engineering write-up](https://openai.com/index/scaling-postgresql/)

## 1. 800 million users doesn’t mean 800 million database connections

Think of a library with 800 million members. That number tells you how many people use the library, not how many show up in the same second, how many need the librarian, or how long each person occupies the desk.

The same distinction applies here:

- **Users** are people using the product.
- **Requests per second** are actions arriving at the application right now.
- **Database queries per second** are SQL operations the application actually sends. One action might send zero queries because of a cache hit, or several because it needs several pieces of data.
- **Open database connections** are reusable channels. A user doesn’t get their own PostgreSQL connection.

OpenAI reported **millions of queries per second** for its PostgreSQL setup. That does not mean the primary executed all of them. The headline user count doesn’t tell you the primary’s peak write rate, which is a much more useful number for understanding whether one writer can cope. [OpenAI](https://openai.com/index/scaling-postgresql/)

## 2. One editor, nearly 50 copies

Imagine a library catalog. **One desk updates the official catalog. Many branches have a copy and can answer questions independently.** If you want to know whether a book exists, there’s usually no reason to call the main desk.

```text
Application needs data
  ├─ Cache hit                          → answer without querying Postgres
  ├─ Ordinary read, cache miss           → one of nearly 50 read replicas
  ├─ Write or read in a write transaction → the PostgreSQL primary
  └─ Suitable write-heavy workload      → a separate sharded data store
```

*Simplified illustration of the routing OpenAI described.* [OpenAI](https://openai.com/index/scaling-postgresql/)

**The replicas copy the data; they don’t divide up the users.** With replication, any suitable replica can answer a read for the same record. With *sharding*, different machines own different slices of the data—for example, shard A owns some users and shard B owns others. Sharding can spread **writes** across machines; read replicas cannot. OpenAI kept this PostgreSQL deployment unsharded and moved shardable, write-heavy workloads to systems such as Azure Cosmos DB. [OpenAI](https://openai.com/index/scaling-postgresql/)

**A copy can be slightly behind.** PostgreSQL records changes in a *write-ahead log* (WAL). Replicas receive and replay that log. If you save a setting and immediately read it from a replica that hasn’t replayed the change, you can see the old value. Keeping the read on the primary when it’s part of the write transaction avoids relying on replica freshness. That’s the trade-off: replicas buy read capacity, but not every read is safe to send to one. [OpenAI](https://openai.com/index/scaling-postgresql/)

## 3. The simple math that makes it work

**Made-up numbers to show the mechanism, not OpenAI’s traffic:** Suppose an application needs 100,000 data operations per second: 95,000 reads and 5,000 writes.

1. The cache serves 90% of the reads. Now only **9,500 reads per second** need a database.
2. If those reads can all go to replicas and split evenly across 50, that’s **190 reads per second per replica**.
3. The primary still handles **all 5,000 writes per second**, plus any reads that need to stay with it.

Now flip the workload: **95,000 writes and 5,000 reads**. The 50 replicas barely help with the problem that matters—the primary still has to accept 95,000 writes. That’s why **making the PostgreSQL workload read-heavy was just as important as adding replicas**.

Also, **one writer doesn’t mean one write at a time**. A single PostgreSQL server can run many transactions concurrently on multiple cores when they aren’t contending for the same resources. But if thousands of transactions try to update the *same row*, they can queue behind one another. And if the primary runs out of CPU or storage throughput, adding another read replica doesn’t fix that.

## 4. The engineering that keeps it working on a bad day

- **Prevent a cache miss from becoming a database stampede.** Say 10,000 requests need the same cached item just as it expires. Without coordination, all 10,000 can query PostgreSQL. With a cache lock or lease, one request fetches the item and refills the cache while the others wait. This is especially useful when demand is concentrated on a few popular keys. [OpenAI](https://openai.com/index/scaling-postgresql/)
- **Reuse connections with PgBouncer.** Application servers borrow from a smaller pool of real PostgreSQL connections instead of constantly opening new ones or leaving large numbers idle. This cuts connection overhead and limits how much work can hit the database at once. It doesn’t make expensive SQL cheap; it stops connection churn from becoming its own bottleneck. [OpenAI](https://openai.com/index/scaling-postgresql/)
- **Remove work from the primary, not just from the read path.** OpenAI eliminated redundant writes, moved suitable write-heavy workloads out, and rate-limited backfills. A write can cost more than changing a value: it can generate log traffic, leave old row versions for PostgreSQL to clean up, and require index maintenance. Avoiding an unnecessary write saves work beyond the original request. [OpenAI](https://openai.com/index/scaling-postgresql/)
- **Don’t let retries turn a slowdown into an outage.** If a database gets slow and every caller retries immediately, it receives *more* work precisely when it can handle *less*. OpenAI used rate limits and targeted load shedding to protect the system from overload. [OpenAI](https://openai.com/index/scaling-postgresql/)

## 5. Why not just add 500 replicas?

Because **every replica needs a stream of changes**. In a direct setup, the primary sends the WAL stream to each replica. As a simple illustration, a 10 MB/s stream sent independently to 50 replicas is roughly **500 MB/s of outbound log traffic**, before overhead. The primary generates the changes once, but it still has to ship them many times.

OpenAI described testing **cascading replication**: the primary sends the log to a smaller number of replicas, and those replicas relay it downstream. That takes fan-out pressure off the primary, but it makes failover more complex—and it still doesn’t create a second writer. [OpenAI](https://openai.com/index/scaling-postgresql/)

**The mental model:** Don’t ask, “Can one PostgreSQL server handle 800 million users?” Ask, **“After cache hits, replica reads, and writes routed to other stores, how much work still lands on the primary at peak?”** That leftover workload—not the size of the user base—is what one writer has to handle.

**Confidence: High** in the architecture OpenAI described. The traffic splits above are illustrations, not measured OpenAI figures.
