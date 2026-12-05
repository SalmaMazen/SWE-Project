CREATE TABLE admins (
	id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email)
);

CREATE TABLE instructors (
	id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	account_status VARCHAR(15) NOT NULL, 
	must_change_password BOOLEAN NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email)
);

CREATE TABLE students (
	id INTEGER NOT NULL, 
	university_id VARCHAR(20) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	email VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	account_status VARCHAR(15) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (university_id), 
	UNIQUE (email)
);

CREATE TABLE questions (
	id INTEGER NOT NULL, 
	instructor_id INTEGER NOT NULL, 
	question_text TEXT NOT NULL, 
	type VARCHAR(20) NOT NULL, 
	topic VARCHAR(100) NOT NULL, 
	explanation TEXT, 
	marks INTEGER NOT NULL, 
	difficulty VARCHAR(20) NOT NULL, 
	locked BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_questions_marks CHECK (marks > 0), 
	FOREIGN KEY(instructor_id) REFERENCES instructors (id)
);

CREATE INDEX ix_questions_instructor_id ON questions (instructor_id);

CREATE TABLE courses (
	id INTEGER NOT NULL, 
	course_code VARCHAR(30) NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	semester VARCHAR(30) NOT NULL, 
	tag VARCHAR(50), 
	instructor_id INTEGER NOT NULL, 
	join_code VARCHAR(20) NOT NULL, 
	is_archived BOOLEAN NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(instructor_id) REFERENCES instructors (id), 
	UNIQUE (join_code)
);

CREATE TABLE question_options (
	id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	option_text TEXT NOT NULL, 
	match_text TEXT, 
	is_correct BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(question_id) REFERENCES questions (id)
);

CREATE INDEX ix_question_options_question_id ON question_options (question_id);

CREATE TABLE enrollments (
	id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	status VARCHAR(10) NOT NULL, 
	enrolled_at DATETIME NOT NULL, 
	dropped_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT unique_student_course UNIQUE (student_id, course_id), 
	FOREIGN KEY(student_id) REFERENCES students (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id)
);

CREATE TABLE quizzes (
	id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	title VARCHAR(150) NOT NULL, 
	instructions TEXT, 
	time_limit_minutes INTEGER NOT NULL, 
	opening_time DATETIME NOT NULL, 
	closing_time DATETIME NOT NULL, 
	passing_percentage FLOAT NOT NULL, 
	feedback_timing VARCHAR(30) NOT NULL, 
	feedback_mode VARCHAR(30) NOT NULL, 
	shuffle_questions BOOLEAN NOT NULL, 
	shuffle_options BOOLEAN NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_quizzes_time_limit CHECK (time_limit_minutes > 0), 
	FOREIGN KEY(course_id) REFERENCES courses (id)
);

CREATE INDEX ix_quizzes_course_id ON quizzes (course_id);

CREATE TABLE quiz_questions (
	id INTEGER NOT NULL, 
	quiz_id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	position INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_quiz_question UNIQUE (quiz_id, question_id), 
	FOREIGN KEY(quiz_id) REFERENCES quizzes (id), 
	FOREIGN KEY(question_id) REFERENCES questions (id)
);

CREATE INDEX ix_quiz_questions_question_id ON quiz_questions (question_id);

CREATE INDEX ix_quiz_questions_quiz_id ON quiz_questions (quiz_id);

CREATE TABLE attempts (
	id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	quiz_id INTEGER NOT NULL, 
	started_at DATETIME NOT NULL, 
	deadline DATETIME NOT NULL, 
	submitted_at DATETIME, 
	status VARCHAR(20) NOT NULL, 
	score FLOAT, 
	percentage FLOAT, 
	passed BOOLEAN, 
	question_order JSON NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_attempt_student_quiz UNIQUE (student_id, quiz_id), 
	FOREIGN KEY(student_id) REFERENCES students (id), 
	FOREIGN KEY(quiz_id) REFERENCES quizzes (id)
);

CREATE TABLE answers (
	id INTEGER NOT NULL, 
	attempt_id INTEGER NOT NULL, 
	question_id INTEGER NOT NULL, 
	selected_answer JSON, 
	marks_earned FLOAT NOT NULL, 
	regraded BOOLEAN NOT NULL, 
	saved_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_answer_attempt_question UNIQUE (attempt_id, question_id), 
	FOREIGN KEY(attempt_id) REFERENCES attempts (id) ON DELETE CASCADE, 
	FOREIGN KEY(question_id) REFERENCES questions (id)
);
