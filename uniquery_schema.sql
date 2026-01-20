-- Create database
CREATE DATABASE IF NOT EXISTS uniquery;
USE uniquery;

-- Users table
CREATE TABLE users (
    userID INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    passwordHash VARCHAR(255) NOT NULL,
    fullName VARCHAR(255) NOT NULL,
    reputationPoints INT DEFAULT 0,
    createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Questions table
CREATE TABLE questions (
    questionID INT AUTO_INCREMENT PRIMARY KEY,
    userID INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    bodyContent TEXT NOT NULL,
    categoryTag ENUM('Academic', 'Administrative', 'Hostel', 'Student Life') NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (userID) REFERENCES users(userID) ON DELETE CASCADE
);

-- Answers table
CREATE TABLE answers (
    answerID INT AUTO_INCREMENT PRIMARY KEY,
    questionID INT NOT NULL,
    userID INT NOT NULL,
    bodyContent TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (questionID) REFERENCES questions(questionID) ON DELETE CASCADE,
    FOREIGN KEY (userID) REFERENCES users(userID) ON DELETE CASCADE
);

-- Votes table
CREATE TABLE votes (
    voteID INT AUTO_INCREMENT PRIMARY KEY,
    userID INT NOT NULL,
    answerID INT NOT NULL,
    voteValue TINYINT NOT NULL CHECK (voteValue IN (-1, 1)),
    createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (userID) REFERENCES users(userID) ON DELETE CASCADE,
    FOREIGN KEY (answerID) REFERENCES answers(answerID) ON DELETE CASCADE,
    UNIQUE KEY unique_user_answer_vote (userID, answerID)
);

-- Indexes for better performance
CREATE INDEX idx_questions_category ON questions(categoryTag);
CREATE INDEX idx_questions_user ON questions(userID);
CREATE INDEX idx_answers_question ON answers(questionID);
CREATE INDEX idx_votes_answer ON votes(answerID);