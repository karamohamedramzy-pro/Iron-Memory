// =====================================================================
// Iron Memory - Database Schema (MongoDB / NoSQL version)
// الذاكرة الحديدية - مخطط قاعدة البيانات (نسخة MongoDB)
// =====================================================================
// How to use:
//   mongosh iron_memory < schema.mongodb.js
//   (or paste it into the MongoDB Compass / Atlas "mongosh" shell)
//
// Design notes for developers:
//   * One database: iron_memory
//   * Documents reference users by userId (ObjectId).
//   * Dates are stored as ISODate (Date), money as Decimal128 or
//     plain numbers, booleans as real booleans.
//   * The app API exchanges JSON with these exact field names:
//       notes:        { title, content, category, pinned }
//       transactions: { type: "income"|"expense", title, amount,
//                       category, date, note }
//       events:       { title, description, event_date, category,
//                       remind_before }
//     category for notes: "supplements" | "gym" | "other"
// =====================================================================

const dbName = "iron_memory";
db = db.getSiblingDB(dbName);

// ---------------------------------------------------------------------
// Collections with light validation (adjust/remove as you like)
// ---------------------------------------------------------------------
db.createCollection("users", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["username", "email", "passwordHash"],
      properties: {
        username: { bsonType: "string" },
        email: { bsonType: "string" },
        phone: { bsonType: ["string", "null"] },
        passwordHash: { bsonType: "string" },
        apiToken: { bsonType: ["string", "null"] },
        createdAt: { bsonType: "date" },
      },
    },
  },
});

db.createCollection("notes", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "title"],
      properties: {
        userId: { bsonType: "objectId" },
        title: { bsonType: "string" },
        content: { bsonType: ["string", "null"] },          // Markdown text
        category: { enum: ["supplements", "gym", "other"] },
        pinned: { bsonType: "bool" },
        createdAt: { bsonType: "date" },
        updatedAt: { bsonType: "date" },
      },
    },
  },
});

db.createCollection("noteShares", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["noteId", "ownerId", "sharedWithId", "permission"],
      properties: {
        noteId: { bsonType: "objectId" },
        ownerId: { bsonType: "objectId" },
        sharedWithId: { bsonType: "objectId" },
        permission: { enum: ["read", "write"] },
      },
    },
  },
});

db.createCollection("transactions", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "type", "title", "amount", "date"],
      properties: {
        userId: { bsonType: "objectId" },
        type: { enum: ["income", "expense"] },
        title: { bsonType: "string" },
        amount: { bsonType: ["double", "decimal", "int", "long"] },
        category: { bsonType: "string" },
        date: { bsonType: ["date", "string"] },             // ISO date
        note: { bsonType: ["string", "null"] },
        createdAt: { bsonType: "date" },
      },
    },
  },
});

db.createCollection("events", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "title", "eventDate"],
      properties: {
        userId: { bsonType: "objectId" },
        title: { bsonType: "string" },
        description: { bsonType: ["string", "null"] },
        eventDate: { bsonType: ["date", "string"] },
        category: { bsonType: "string" },
        remindBefore: { bsonType: ["int", "long"] },
        createdAt: { bsonType: "date" },
      },
    },
  },
});

db.createCollection("tasks", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["userId", "taskDate", "text"],
      properties: {
        userId: { bsonType: "int" },
        taskDate: { bsonType: "string" },
        text: { bsonType: "string" },
        done: { bsonType: "bool" },
        createdAt: { bsonType: "date" },
      },
    },
  },
});
db.tasks.createIndex({ userId: 1, taskDate: 1, _id: 1 });

db.createCollection("syncSettings");

// ---------------------------------------------------------------------
// Indexes
// ---------------------------------------------------------------------
db.users.createIndex({ username: 1 }, { unique: true });
db.users.createIndex({ email: 1 }, { unique: true });
db.users.createIndex({ phone: 1 }, { unique: true, sparse: true });
db.users.createIndex({ apiToken: 1 }, { sparse: true });

db.notes.createIndex({ userId: 1, pinned: -1, updatedAt: -1 });
db.noteShares.createIndex(
  { noteId: 1, sharedWithId: 1 }, { unique: true });
db.transactions.createIndex({ userId: 1, date: -1 });
db.events.createIndex({ userId: 1, eventDate: 1 });

// ---------------------------------------------------------------------
// Example documents (commented out - remove the // to insert samples)
// Typical monthly net query for a user:
//   db.transactions.aggregate([
//     { $match: { userId: ObjectId("..."), 
//                 date: { $gte: ISODate("2026-12-01"),
//                         $lt:  ISODate("2027-01-01") } } },
//     { $group: { _id: "$type", total: { $sum: "$amount" } } }
//   ])
// ---------------------------------------------------------------------
// const uid = new ObjectId();
// db.users.insertOne({ _id: uid, username: "coach",
//   email: "coach@gym.local", phone: "0550000000",
//   passwordHash: "...", apiToken: "...", createdAt: new Date() });
