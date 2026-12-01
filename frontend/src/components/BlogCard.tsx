import { useState } from "react";

type BlogCardProps = {
  title: string;
  description: string;
};

function BlogCard({ title, description }: BlogCardProps) {

  // Create a state variable called likes
  // Initial value is 0
  const [likes, setLikes] = useState(0);

  // Function to increase likes
  function handleLike() {
    setLikes(likes + 1);
  }

  return (
    <div>
      <h2>{title}</h2>

      <p>{description}</p>

      <p>Likes: {likes}</p>

      <button onClick={handleLike}>
        Like
      </button>
    </div>
  );
}

export default BlogCard;